import asyncio
import shutil
import subprocess
import sys

import pytest
from mcp import Client, StdioServerParameters


def test_mcp_stdio_decisions_across_worktrees(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("Git is required for the MCP worktree integration test.")

    def git(cwd, *args):
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    primary = tmp_path / "main checkout"
    linked = tmp_path / "linked checkout"
    independent = tmp_path / "independent clone"
    db = tmp_path / "shared memory.sqlite3"
    primary.mkdir()
    git(primary, "init", "--quiet")
    source = primary / "storage.txt"
    source.write_text("original evidence", encoding="utf-8")
    git(primary, "add", "--", source.name)
    git(
        primary, "-c", "user.name=AgentMemory Test", "-c", "user.email=mcp@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "-m", "Record source",
    )
    git(primary, "worktree", "add", "--quiet", "--detach", str(linked))
    git(tmp_path, "clone", "--quiet", str(primary), str(independent))

    def client(worktree, *, mode="auto"):
        return Client(
            StdioServerParameters(
                command=sys.executable,
                args=["-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(db)],
                cwd=tmp_path,
            ),
            mode=mode,
            read_timeout_seconds=15,
        )

    async def exercise():
        async with client(primary) as producer:
            assert producer.protocol_version == "2026-07-28"
            listing = await producer.list_tools()
            tools = {tool.name: tool for tool in listing.tools}
            assert set(tools) == {"memory_store", "memory_get", "memory_search"}
            assert tools["memory_get"].annotations.read_only_hint is True
            assert tools["memory_search"].annotations.read_only_hint is True
            assert tools["memory_store"].annotations.read_only_hint is False

            empty = await producer.call_tool("memory_search", {"request": {"query": "SQLite"}})
            missing = await producer.call_tool("memory_get", {"request": {"decision_id": 1}})
            assert empty.structured_content == {"decisions": []}
            assert missing.is_error and missing.content[0].text.endswith("Decision not found.")
            missing_message = missing.content[0].text
            assert not db.exists()

            invalid = await producer.call_tool(
                "memory_store",
                {"request": {"title": "SQLite", "body": "Local decision", "project_id": "other"}},
            )
            assert invalid.is_error
            assert not db.exists()

            saved = await producer.call_tool(
                "memory_store",
                {"request": {
                    "title": "Use SQLite",
                    "body": "Store decisions locally.",
                    "evidence_paths": [source.name],
                }},
            )
            assert not saved.is_error
            decision_id = saved.structured_content["decision_id"]

            async with client(linked, mode="legacy") as consumer:
                assert consumer.protocol_version.startswith("2025-")
                found = await consumer.call_tool(
                    "memory_get", {"request": {"decision_id": decision_id}}
                )
                assert not found.is_error
                assert found.structured_content["body"] == "Store decisions locally."
                assert found.structured_content["status"] == "available"
                assert found.structured_content["untrusted_data"] is True
                matches = await consumer.call_tool(
                    "memory_search", {"request": {"query": "SQLite locally", "limit": 1}}
                )
                assert matches.structured_content["decisions"][0]["decision_id"] == decision_id

            async with client(independent) as other:
                missing = await other.call_tool("memory_get", {"request": {"decision_id": decision_id}})
                matches = await other.call_tool("memory_search", {"request": {"query": "SQLite"}})
                assert missing.is_error and missing.content[0].text == missing_message
                assert matches.structured_content == {"decisions": []}

            source.write_text("changed evidence", encoding="utf-8")
            stale = await producer.call_tool("memory_get", {"request": {"decision_id": decision_id}})
            stale_search = await producer.call_tool("memory_search", {"request": {"query": "SQLite"}})
            for item in (stale.structured_content, stale_search.structured_content["decisions"][0]):
                assert item["status"] == "needs_review"
                assert "Source file changed" in item["review_reasons"][0]
                assert item.get("title") is None and item.get("body") is None

    async def exercise_with_timeout():
        async with asyncio.timeout(60):
            await exercise()

    asyncio.run(exercise_with_timeout())
