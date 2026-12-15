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

from . import independent_retrieval_fixture, retrieval_fixture, tuning_retrieval_fixture
from .retrieval_fixture import Query, build_worktree, seed_database
from .retrieval_metrics import summarize_relevance, timing_percentiles


FIXTURES = {
    "baseline": retrieval_fixture,
    "independent": independent_retrieval_fixture,
    "tuning": tuning_retrieval_fixture,
}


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


async def measure_cache(client: Client, mode: str, database: Path, query: str, limit: int) -> dict:
    empty, populated = [], []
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
    queries: tuple[Query, ...], *, measure_cache_pairs: bool,
) -> dict:
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database)],
        cwd=worktree,
        env={"AGENTMEMORY_MODEL_DIR": str(model_directory())},
    )
    cache = None
    initial_db_bytes = database.stat().st_size
    started = perf_counter()
    async with Client(parameters, read_timeout_seconds=600) as client:
        startup_ms = (perf_counter() - started) * 1000
        cold, cold_ms = await search(client, mode, queries[0].text, limit)
        violations = safety_violations(cold, ids)
        timings = []
        first_round = []
        review_hits = 0
        for round_number in range(rounds):
            for query in queries:
                decisions, elapsed = await search(client, mode, query.text, limit)
                timings.append(elapsed)
                violations += safety_violations(decisions, ids)
                if round_number == 0:
                    relevant = {ids[key] for key in query.relevant}
                    first_round.append((relevant, decisions))
                    review_hits += sum(item["status"] == "needs_review" for item in decisions)
        if cold != first_round[0][1]:
            raise RuntimeError(f"{mode} returned different results after populating the cache.")
        if mode != "lexical" and measure_cache_pairs:
            cache = await measure_cache(client, mode, database, queries[0].text, limit)

    names = {decision_id: name for name, decision_id in ids.items()}
    cases = list(zip(queries, first_round, strict=True))
    unrelated = [
        decisions
        for query, (_, decisions) in cases
        if not query.relevant and not query.expects_review
    ]
    review_cases = [decisions for query, (_, decisions) in cases if query.expects_review]
    categories = sorted({query.category for query in queries} - {"general"})
    return {
        "startup_ms": round(startup_ms, 2),
        "cold_first_query_ms": round(cold_ms, 2),
        "warm": timing_percentiles(timings),
        "vector_cache": cache,
        "database_growth_bytes": database.stat().st_size - initial_db_bytes,
        "relevance": summarize_relevance(first_round, limit),
        "categories": {
            category: summarize_relevance([result for query, result in cases if query.category == category], limit)
            for category in categories
        },
        "unrelated_queries": len(unrelated),
        "empty_unrelated_queries": sum(not decisions for decisions in unrelated),
        "review_hits_first_round": review_hits,
        "review_queries": len(review_cases),
        "queries_returning_review": sum(
            any(item["status"] == "needs_review" for item in decisions) for decisions in review_cases
        ),
        "safety_violations": violations,
        "queries": {
            query.name: [
                {"record": names[item["decision_id"]], "status": item["status"]}
                for item in decisions
            ]
            for query, (_, decisions) in cases
        },
    }


async def benchmark(
    rounds: int, limit: int, *, fixture_name: str = "baseline", records: int | None = None,
) -> dict:
    fixture = FIXTURES[fixture_name]
    with TemporaryDirectory(prefix="agentmemory-retrieval-") as directory:
        root = Path(directory)
        worktree = root / "project"
        source = build_worktree(worktree)
        databases = {mode: root / f"{mode}.sqlite3" for mode in MODES}
        fixtures = {
            mode: seed_database(database, worktree, source, decisions=fixture.DECISIONS, records=records)
            for mode, database in databases.items()
        }
        source.write_text("Keep events for 90 days.", encoding="utf-8")
        modes = {
            mode: await measure(
                mode, database, worktree, fixtures[mode], rounds, limit, fixture.QUERIES,
                measure_cache_pairs=records is None,
            )
            for mode, database in databases.items()
        }

    checkout = Path(__file__).resolve().parents[1]
    return {
        "fixture": fixture.FIXTURE_VERSION,
        "records": len(fixtures[MODES[0]]),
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
    parser.add_argument("--fixture", choices=FIXTURES, default="baseline")
    parser.add_argument("--records", type=int, help="Total records, including deterministic background decisions.")
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds must be positive.")
    if args.records is not None and args.records < 1:
        parser.error("--records must be positive.")
    try:
        results = asyncio.run(benchmark(args.rounds, args.limit, fixture_name=args.fixture, records=args.records))
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(results, indent=2))
    return int(any(metrics["safety_violations"] for metrics in results["modes"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
