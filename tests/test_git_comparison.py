import sqlite3
from contextlib import closing
from threading import Event

import pytest
from test_git_discovery import commit, git, project as project

from agentmemory.git_intelligence.comparison import compare
from agentmemory.git_intelligence.service import clear, review, report, scan


def test_rotate_only_on_success(project):
    root = project.directory
    manifest = root / "package.json"
    manifest.write_text('{"name":"app"}')
    first = commit(root, "Initial")
    scan(project)
    assert compare(project)["state"] == "no_baseline"
    review(project, report(project, kind="manifest")["items"][0]["id"], "dismiss")
    manifest.write_text('{"name":"app","dependencies":{"redis":"*"}}')
    (root / "added.py").write_bytes(b"pass")
    second = commit(root, "Add")
    scan(project)
    result = compare(project)
    assert result["previous"] == first and result["current"] == second
    assert result["counts"]["added"] and result["counts"]["changed"]
    assert compare(project, "dependency")["items"][0]["title"] == "Added redis"
    assert scan(project)["cached"] and compare(project) == result
    event = Event()
    event.set()
    with pytest.raises(ValueError):
        scan(project, cancel=event)
    assert compare(project) == result
    git(root, "revert", "--no-edit", second)
    scan(project)
    assert compare(project)["counts"]["removed"] >= 1
    assert report(project, kind="manifest")["items"][0]["review"] == "dismissed"
    scan(project, quick=True)
    assert compare(project)["state"] == "no_baseline"
    (root / ".env").write_text("hidden")
    manifest.unlink()
    commit(root, "Remove")
    scan(project, quick=True)
    result = compare(project)
    assert result["state"] == "partial" and "removed" not in result["counts"]
    clear(project)
    with closing(sqlite3.connect(project.database)) as db:
        for table in ("git_previous_finding", "git_previous_scan", "git_lineage"):
            assert not db.execute(f"SELECT 1 FROM {table}").fetchone()
