import asyncio
import json
import sqlite3
from contextlib import closing
import shutil
import subprocess
import sys

import pytest
from mcp import Client, StdioServerParameters

from agentmemory._mcp.context_budget import fit_context
from agentmemory._mcp.schemas import DecisionResult, SearchResult


def test_context_budget_counts_escaped_utf8_and_reports_omitted_reviews():
    oversized_review = DecisionResult(
        decision_id=1, status="needs_review", review_reasons=["Changed path: " + "ç" * 495] * 2,
    )
    exact = DecisionResult(decision_id=2, status="available", title="Başlık", body='🐍"\\\n' * 125)
    result = SearchResult(decisions=[oversized_review, exact])
    expected = SearchResult(decisions=[exact], omitted_decisions=1, omitted_review_decisions=1)
    boundary = len(expected.model_dump_json(indent=2).encode("utf-8"))

    fitted = fit_context(result, boundary)
    assert fitted == expected
    smaller = fit_context(result, boundary - 1)
    assert smaller.decisions == []
    assert smaller.omitted_decisions == 2
    assert smaller.omitted_review_decisions == 1
    assert result.decisions == [oversized_review, exact]


def test_mcp_context_budget_includes_envelope_and_preserves_review_and_checkpoint(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("Git is required for the MCP context budget integration test.")

    worktree = tmp_path / "project"
    worktree.mkdir()
    source = worktree / "evidence.txt"
    source.write_text("Original", encoding="utf-8")
    for args in (
        ("init", "--quiet"), ("add", "evidence.txt"),
        ("-c", "user.name=AgentMemory Test", "-c", "user.email=mcp@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks", "commit", "-qm", "Seed evidence"),
    ):
        subprocess.run(["git", *args], cwd=worktree, check=True, capture_output=True)

    for variable in ("LOCALAPPDATA", "XDG_DATA_HOME", "HOME"):
        monkeypatch.setenv(variable, str(tmp_path))
    params = StdioServerParameters(
        env={"LOCALAPPDATA": str(tmp_path), "XDG_DATA_HOME": str(tmp_path), "HOME": str(tmp_path)},
        command=sys.executable,
        args=["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(tmp_path / "memory.sqlite3")],
        cwd=tmp_path,
    )

    def within_budget(response, budget):
        assert not response.is_error, response.content
        text = response.content[0].text
        assert len(text.encode("utf-8")) <= budget
        assert json.loads(text) == response.structured_content
        return response.structured_content

    async def exercise():
        async with Client(params, mode="legacy", read_timeout_seconds=15) as client:
            async def call(tool, **request):
                return await client.call_tool(tool, {"request": request})

            excerpt = '🐍"\\\n' * 110
            for number in range(8):
                saved = await call("memory_store", title=f"Budget fixture {number}", body=excerpt)
                assert not saved.is_error, saved.content

            active = await call("memory_store", title="Budget compact", body="Short and usable.")
            stale = await call("memory_store", title="Budget review", body="Stale content to withhold.",
                               evidence_paths=[source.name])
            active_id = active.structured_content["decision_id"]
            stale_id = stale.structured_content["decision_id"]
            handoff = await call("session_checkpoint", request_key="byte-limit", objective="Continue the benchmark",
                                 remaining=["🐍" * 250] * 2, decision_ids=[active_id, stale_id])
            assert not handoff.is_error, handoff.content
            checkpoint_id = handoff.structured_content["checkpoint_id"]
            source.write_text("Changed", encoding="utf-8")

            full = within_budget(await call("memory_search", query="Budget", limit=10, byte_budget=32768), 32768)
            default = within_budget(await call("memory_search", query="Budget", limit=10), 8192)
            small = within_budget(await call("memory_search", query="Budget", limit=10, byte_budget=1024), 1024)
            assert len(full["decisions"]) == 10 and "omitted_decisions" not in full
            assert len(default["decisions"]) + default["omitted_decisions"] == 10
            assert small["omitted_decisions"] == 8
            assert small["decisions"] == [item for item in full["decisions"] if item["decision_id"] in (active_id, stale_id)]
            reviewed = next(item for item in small["decisions"] if item["decision_id"] == stale_id)
            assert reviewed["status"] == "needs_review"
            assert reviewed["title"] is None and reviewed["body"] is None
            assert "Source file changed" in reviewed["review_reasons"][0]

            brief = within_budget(await call("session_resume", checkpoint_id=checkpoint_id, byte_budget=1024), 1024)
            assert brief["status"] == "available" and brief["checkpoint_omitted"] is True
            assert brief["checkpoint"] is None and brief["checkpoint_id"] == checkpoint_id
            assert brief["decisions"] == sorted(small["decisions"], key=lambda item: item["decision_id"])
            restored = within_budget(await call("session_resume", checkpoint_id=checkpoint_id), 8192)
            assert restored["checkpoint"]["remaining"] == ["🐍" * 250] * 2
            assert "checkpoint_omitted" not in restored

            for value in (1023, 32769, "1024", True):
                for tool, request in (
                    ("memory_search", {"query": "Budget"}), ("session_resume", {"checkpoint_id": checkpoint_id}),
                ):
                    invalid = await call(tool, byte_budget=value, **request)
                    assert invalid.is_error and "Invalid tool arguments" in invalid.content[0].text

    asyncio.run(exercise())

    from agentmemory.usage import usage_path
    with closing(sqlite3.connect(usage_path())) as connection:
        rows = connection.execute(
            "SELECT tool, calls, reduced, before_bytes, sent_bytes FROM daily_usage ORDER BY tool"
        ).fetchall()
    totals = {tool: (calls, reduced, before, sent) for tool, calls, reduced, before, sent in rows}
    assert totals["memory_store"][0] == 10
    assert totals["memory_search"][:2] == (3, 2)
    assert totals["session_resume"][:2] == (2, 1)
    assert totals["session_resume"][2] > totals["session_resume"][3]
    assert totals["session_checkpoint"][2] == totals["session_checkpoint"][3]
