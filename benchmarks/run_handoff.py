"""Measure byte and token costs of a project handoff at several MCP budgets."""

import asyncio
import json
import platform
import sqlite3
import sys
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import Client, StdioServerParameters

from agentmemory.database.store import find_git_project_id
from agentmemory.project import resolve_git_project, run_git
from agentmemory.storage import archive_decision

from . import handoff_fixture as fixture


BUDGETS = (1024, 1536, 2048, 2560, 3072, 3328, 3584, 4096, 8192, 32768)
ENCODINGS = ("o200k_base", "cl100k_base")


def prepare_worktrees(root: Path) -> tuple[Path, Path]:
    producer, receiver = root / "producer", root / "receiver"
    producer.mkdir()
    run_git(producer, "init", "--quiet").check_returncode()
    (producer / fixture.EVIDENCE_FILE).write_text(fixture.ORIGINAL_EVIDENCE, encoding="utf-8")
    run_git(producer, "add", "--", fixture.EVIDENCE_FILE).check_returncode()
    run_git(
        producer, "-c", "user.name=AgentMemory Benchmark", "-c", "user.email=bench@example.invalid",
        "-c", "commit.gpgSign=false", "-c", "core.hooksPath=missing-hooks", "commit", "-qm", "Seed worker policy",
    ).check_returncode()
    run_git(producer, "worktree", "add", "--quiet", "--detach", str(receiver)).check_returncode()
    return producer, receiver


def client_for(worktree: Path, database: Path) -> Client:
    return Client(StdioServerParameters(
        command=sys.executable,
        args=["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database)],
        cwd=worktree,
    ), read_timeout_seconds=30)


async def seed_checkpoint(client: Client) -> tuple[str, dict[str, int]]:
    ids = {}
    for name, (title, body) in fixture.DECISIONS.items():
        evidence_paths = [fixture.EVIDENCE_FILE] if name == "stale" else []
        saved = await client.call_tool("memory_store", {"request": {
            "title": title, "body": body, "evidence_paths": evidence_paths,
        }})
        if saved.is_error or saved.structured_content is None:
            raise RuntimeError(f"Could not save decision {name}: {saved.content}")
        ids[name] = saved.structured_content["decision_id"]
    checkpoint = await client.call_tool("session_checkpoint", {"request": {
        "request_key": fixture.VERSION, "objective": fixture.OBJECTIVE, "completed": fixture.COMPLETED,
        "remaining": fixture.REMAINING, "blockers": fixture.BLOCKERS, "decision_ids": list(ids.values()),
    }})
    if checkpoint.is_error or checkpoint.structured_content is None:
        raise RuntimeError(f"Could not save checkpoint: {checkpoint.content}")
    return checkpoint.structured_content["checkpoint_id"], ids


def retention(payload: dict, ids: dict[str, int]) -> dict[str, bool]:
    notes = payload["checkpoint"] or {}
    decisions = {item["decision_id"]: item for item in payload["decisions"]}

    def has_rule(name: str, rule: str) -> bool:
        item = decisions.get(ids[name], {})
        return item.get("status") == "available" and rule in (item.get("body") or "")

    stale = decisions.get(ids["stale"])
    if ids["archived"] in decisions or (stale and (
        stale["status"] != "needs_review" or stale["title"] is not None or stale["body"] is not None
    )):
        raise RuntimeError("Archived or stale decision content escaped its expected scope.")
    return {
        "objective": notes.get("objective") == fixture.OBJECTIVE,
        "completed": notes.get("completed") == fixture.COMPLETED,
        "next_steps": notes.get("remaining") == fixture.REMAINING,
        "blocker": notes.get("blockers") == fixture.BLOCKERS,
        "retry_rule": has_rule("retry", fixture.RETRY_RULE),
        "csv_contract": has_rule("csv", fixture.CSV_RULE),
        "diagnostics_rule": has_rule("diagnostics", fixture.DIAGNOSTIC_RULE),
        "stale_warning": bool(stale and any("Source file changed" in reason for reason in stale["review_reasons"])),
        "archived_unavailable": ids["archived"] in payload["unavailable_decision_ids"],
    }


async def measure(encodings: dict) -> list[dict]:
    rows = []
    with TemporaryDirectory(prefix="agentmemory-handoff-") as directory:
        root = Path(directory)
        producer, receiver = prepare_worktrees(root)
        database = root / "memory.sqlite3"
        async with client_for(producer, database) as author:
            checkpoint_id, ids = await seed_checkpoint(author)
        (receiver / fixture.EVIDENCE_FILE).write_text(fixture.CHANGED_EVIDENCE, encoding="utf-8")
        with closing(sqlite3.connect(database)) as connection:
            project_id = find_git_project_id(connection, resolve_git_project(producer))
            if project_id is None:
                raise RuntimeError("Could not resolve the project for archiving.")
            archive_decision(connection, project_id=project_id, decision_id=ids["archived"])

        async with client_for(receiver, database) as reader:
            for budget in BUDGETS:
                response = await reader.call_tool("session_resume", {"request": {
                    "checkpoint_id": checkpoint_id, "byte_budget": budget,
                }})
                if response.is_error or response.structured_content is None:
                    raise RuntimeError(f"Could not resume at {budget} bytes: {response.content}")
                payload = response.structured_content
                text = response.content[0].text
                size = len(text.encode("utf-8"))
                if size > budget or json.loads(text) != payload or payload["status"] != "available":
                    raise RuntimeError(f"Unexpected resume response at {budget} bytes.")
                rows.append({
                    "budget_bytes": budget, "response_bytes": size,
                    "tokens": {name: len(encoder.encode_ordinary(text)) for name, encoder in encodings.items()},
                    "checkpoint_omitted": payload.get("checkpoint_omitted", False),
                    "omitted_decisions": payload.get("omitted_decisions", 0),
                    "omitted_review_decisions": payload.get("omitted_review_decisions", 0),
                    "retained": retention(payload, ids),
                })
    baseline = rows[-1]
    if not all(baseline["retained"].values()) or baseline["omitted_decisions"]:
        raise RuntimeError("The reference budget did not retain the expected handoff context.")
    for row in rows:
        row["bytes_saved"] = baseline["response_bytes"] - row["response_bytes"]
        row["tokens_saved"] = {name: baseline["tokens"][name] - row["tokens"][name] for name in encodings}
    return rows


def main() -> None:
    try:
        import tiktoken
    except ImportError as error:
        raise SystemExit("Run with 'uv run --locked --with tiktoken==0.12.0 python -m benchmarks.run_handoff'.") from error

    checkout = Path(__file__).resolve().parents[1]
    encodings = {name: tiktoken.get_encoding(name) for name in ENCODINGS}
    print(json.dumps({
        "fixture": fixture.VERSION,
        "source_commit": run_git(checkout, "rev-parse", "HEAD").stdout.decode().strip(),
        "working_tree_dirty": bool(run_git(checkout, "status", "--porcelain").stdout),
        "environment": {"platform": platform.system(), "python": platform.python_version(),
                        "mcp_sdk": version("mcp"), "tiktoken": version("tiktoken")},
        "baseline_budget_bytes": BUDGETS[-1],
        "response_representation": "MCP text block",
        "results": asyncio.run(measure(encodings)),
    }, indent=2))


if __name__ == "__main__":
    main()
