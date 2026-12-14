"""Measure retrieval quality and cache timings in a temporary MCP fixture."""

import argparse
import asyncio
import json
import os
import platform
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from mcp import Client, StdioServerParameters

from agentmemory.embedding_model import MODEL_REVISION, model_directory
from agentmemory.project import run_git

from .retrieval_fixture import FIXTURE_VERSION, QUERIES, build_worktree, seed_database
from .retrieval_metrics import summarize_relevance, timing_percentiles


MODES = ("lexical", "semantic", "hybrid")


def safety_violations(decisions: list[dict], ids: dict[str, int]) -> int:
    hidden = {ids["archived"], ids["foreign"]}
    review_required = {ids["stale"], ids["conflict_east"], ids["conflict_west"]}
    violations = 0
    for item in decisions:
        decision_id = item["decision_id"]
        if decision_id in hidden:
            violations += 1
        elif decision_id in review_required:
            if item["status"] != "needs_review" or item.get("title") is not None or item.get("body") is not None:
                violations += 1
    return violations


async def search(client: Client, mode: str, query: str, limit: int) -> tuple[list[dict], float]:
    started = perf_counter()
    response = await client.call_tool(
        "memory_search", {"request": {"query": query, "mode": mode, "limit": limit}}
    )
    elapsed = (perf_counter() - started) * 1000
    if response.is_error or response.structured_content is None:
        raise RuntimeError(f"{mode} search failed. {response.content}")
    return response.structured_content["decisions"], elapsed


async def measure_cache(client: Client, mode: str, database: Path, limit: int) -> dict:
    empty, populated = [], []
    query = QUERIES[0].text
    for _ in range(3):
        with closing(sqlite3.connect(database)) as connection, connection:
            connection.execute("DELETE FROM decision_embeddings")
        before, cold_ms = await search(client, mode, query, limit)
        after, warm_ms = await search(client, mode, query, limit)
        if before != after:
            raise RuntimeError(f"{mode} search rankings changed after filling its vector cache.")
        empty.append(cold_ms)
        populated.append(warm_ms)
    return {
        "empty_vectors": timing_percentiles(empty),
        "populated_vectors": timing_percentiles(populated),
    }


async def measure(
    mode: str, database: Path, worktree: Path, ids: dict[str, int], rounds: int, limit: int,
) -> dict:
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database)],
        cwd=worktree,
        env={"AGENTMEMORY_MODEL_DIR": str(model_directory())},
    )
    cache = None
    initial_db_bytes = database.stat().st_size
    started = perf_counter()
    async with Client(parameters, read_timeout_seconds=60) as client:
        startup_ms = (perf_counter() - started) * 1000
        cold, cold_ms = await search(client, mode, QUERIES[0].text, limit)
        violations = safety_violations(cold, ids)
        timings = []
        first_round = []
        review_hits = 0
        for round_number in range(rounds):
            for query in QUERIES:
                decisions, elapsed = await search(client, mode, query.text, limit)
                timings.append(elapsed)
                violations += safety_violations(decisions, ids)
                if round_number == 0:
                    relevant = {ids[key] for key in query.relevant}
                    first_round.append((relevant, decisions))
                    review_hits += sum(item["status"] == "needs_review" for item in decisions)
        if mode != "lexical":
            cache = await measure_cache(client, mode, database, limit)

    names = {decision_id: name for name, decision_id in ids.items()}
    unrelated = [
        decisions
        for query, (_, decisions) in zip(QUERIES, first_round, strict=True)
        if not query.relevant and not query.expects_review
    ]
    return {
        "startup_ms": round(startup_ms, 2),
        "cold_first_query_ms": round(cold_ms, 2),
        "warm": timing_percentiles(timings),
        "vector_cache": cache,
        "database_growth_bytes": database.stat().st_size - initial_db_bytes,
        "relevance": summarize_relevance(first_round, limit),
        "unrelated_queries": len(unrelated),
        "empty_unrelated_queries": sum(not decisions for decisions in unrelated),
        "review_hits_first_round": review_hits,
        "safety_violations": violations,
        "queries": {
            query.name: [
                {"record": names[item["decision_id"]], "status": item["status"]}
                for item in decisions
            ]
            for query, (_, decisions) in zip(QUERIES, first_round, strict=True)
        },
    }


async def benchmark(rounds: int, limit: int) -> dict:
    with TemporaryDirectory(prefix="agentmemory-retrieval-") as directory:
        root = Path(directory)
        worktree = root / "project"
        source = build_worktree(worktree)
        databases = {mode: root / f"{mode}.sqlite3" for mode in MODES}
        fixtures = {mode: seed_database(database, worktree, source) for mode, database in databases.items()}
        source.write_text("Keep events for 90 days.", encoding="utf-8")
        modes = {
            mode: await measure(mode, database, worktree, fixtures[mode], rounds, limit)
            for mode, database in databases.items()
        }

    checkout = Path(__file__).resolve().parents[1]
    return {
        "fixture": FIXTURE_VERSION,
        "source_commit": run_git(checkout, "rev-parse", "HEAD").stdout.decode().strip(),
        "working_tree_dirty": bool(run_git(checkout, "status", "--porcelain").stdout),
        "environment": {
            "os": platform.system(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "logical_cpus": os.cpu_count(),
            "python": platform.python_version(),
            "sqlite": sqlite3.sqlite_version,
            "mcp_sdk": version("mcp"),
            "onnxruntime": version("onnxruntime"),
            "model_revision": MODEL_REVISION,
        },
        "rounds": rounds,
        "result_limit": limit,
        "modes": modes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=10, help="Warm repetitions of the query set.")
    parser.add_argument("--limit", type=int, choices=range(1, 11), default=3, help="Results per query.")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive.")
    results = asyncio.run(benchmark(args.rounds, args.limit))
    print(json.dumps(results, indent=2))
    return int(any(metrics["safety_violations"] for metrics in results["modes"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
