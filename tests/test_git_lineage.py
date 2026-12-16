import asyncio
import sys
import json
from mcp import Client, StdioServerParameters
from agentmemory._mcp.launch import server_args
from test_git_discovery import commit, project as project
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.git_intelligence.service import report, scan
from agentmemory.git_intelligence.summary import summary


def test_exact_chain_and_reuse(project, monkeypatch):
    root = project.directory
    source = root / "a.py"
    source.write_bytes(b"import math")
    commit(root, "First")
    source.write_bytes(b"import sqlite3")
    commit(root, "Change")
    source.rename(root / "b.py")
    first = commit(root, "Move")
    (root / "b.py").rename(root / "c.py")
    second = commit(root, "Move again")
    source.write_bytes(b"pass")
    commit(root, "Unrelated")
    scan(project)
    assert report(project, file="a.py")["lineage"] == []
    assert not report(project, file="absent.py")["complete"]
    monkeypatch.chdir(root)
    result = CliRunner().invoke(app, ["git", "explain", "--file", "c.py", "--db", str(project.database)])
    assert result.exit_code == 0, result.output
    data = json.loads(result.stdout)
    assert data["complete"] and [r["commit"] for r in data["lineage"]] == [second, first]
    small = summary(project, file="c.py", budget=1024)
    assert small["lineage"][0]["previous_path"] == "b.py"
    assert len(json.dumps(small, ensure_ascii=False, indent=2).encode()) <= 1024
    async def lookup():
        params = StdioServerParameters(command=sys.executable, args=server_args(root, project.database),
                                       cwd=root, env={"AGENTMEMORY_USAGE":"0"})
        async with Client(params, read_timeout_seconds=30) as client:
            result = await client.call_tool("git_explain", {"file":"c.py", "byte_budget":1024})
            assert not result.is_error
            assert result.structured_content["lineage"] == small["lineage"]
            assert len(result.content[0].text.encode()) <= 1024

    asyncio.run(lookup())
    scan(project, limit=2)
    assert not report(project, file="c.py")["complete"]
