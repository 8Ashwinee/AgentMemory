import asyncio
import json
import sys
from dataclasses import replace

import pytest
from mcp import Client, StdioServerParameters
from test_git_discovery import commit, git, project as project
from typer.testing import CliRunner

from agentmemory._mcp.launch import server_args
from agentmemory.cli import app
from agentmemory.git_intelligence.session_changes import session_changes
from agentmemory.project import resolve_git_project


def test_resume_changes_and_isolation(project, tmp_path, monkeypatch):
    root = project.directory
    monkeypatch.chdir(root)
    file = root / "cache.py"
    file.write_bytes(b"import math")
    start = commit(root, "First")

    async def exercise():
        server = StdioServerParameters(command=sys.executable, args=server_args(root, project.database),
                                       cwd=tmp_path, env={"AGENTMEMORY_USAGE": "0"})
        async with Client(server, read_timeout_seconds=35) as client:
            async def call(tool, **kwargs):
                res = await client.call_tool(tool, {"request": kwargs})
                assert not res.is_error, res
                return res.structured_content

            decision = await call("memory_store", title="Cache", body="Use math", evidence_paths=["cache.py"])
            saved = await call("session_checkpoint", request_key="delta", objective="Check state",
                               decision_ids=[decision["decision_id"]])
            key = saved["checkpoint_id"]
            assert saved["git_commit"] == start
            assert session_changes(project, checkpoint_id=key)["changed_files"] == 0
            file.write_bytes(b"import sqlite3")
            commit(root, "Replace")
            (root / "new.py").write_bytes(b"pass")
            (root / ".env").write_bytes(b"private")
            commit(root, "Extend")
            assert "changes" not in await call("session_resume", checkpoint_id=key)
            result = await call("session_resume", checkpoint_id=key, include_changes=True)
            delta = result["changes"]
            assert delta["commit_count"] == 2 and delta["changed_files"] == 2
            assert delta["affected_decision_ids"] == [decision["decision_id"]]
            assert result["decisions"][0]["status"] == "needs_review"
            assert ".env" not in str(delta) and delta["state"] == "partial"
            compact = await call("session_resume", session_id=saved["session_id"],
                                 include_changes=True, byte_budget=1024)
            assert len(json.dumps(compact, ensure_ascii=False, indent=2).encode()) <= 1024
            return key

    key = asyncio.run(exercise())
    response = CliRunner().invoke(app, ["session", "changes", "--db", str(project.database),
                              "--checkpoint-id", key, "--json", "--limit", "1"])
    assert response.exit_code == 0, response.output
    assert json.loads(response.stdout)["truncated"]
    other = tmp_path / "linked"
    git(root, "worktree", "add", "--detach", str(other), start)
    linked = replace(project, directory=other, scope=resolve_git_project(other))
    assert session_changes(linked, checkpoint_id=key)["commit_count"] == 0
    clone = tmp_path / "clone"
    git(root, "clone", "-q", str(root), str(clone))
    with pytest.raises(ValueError, match="not found"):
        session_changes(replace(project, directory=clone, scope=resolve_git_project(clone)), checkpoint_id=key)
    git(root, "checkout", "-q", "--orphan", "rewritten")
    commit(root, "New root")
    assert session_changes(project, checkpoint_id=key)["state"] == "diverged"
    assert session_changes(replace(project, scope="named"), checkpoint_id=key)["state"] == "named"
