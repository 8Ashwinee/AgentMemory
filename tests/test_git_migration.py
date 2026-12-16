import json
import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest
from test_git_discovery import commit, git, project as project

from agentmemory.git_intelligence import snapshots
from agentmemory.git_intelligence.comparison import compare
from agentmemory.git_intelligence.service import report, review, scan, status
from agentmemory.project import resolve_git_project


def test_old_snapshot_keeps_review_and_saved_decision(project):
    (project.directory / "api.py").write_bytes(b"pass")
    commit(project.directory, "Initial")
    scan(project)
    row = report(project, kind="module")["items"][0]
    review(project, row["id"], "decision", "API", "Keep public interface")
    with closing(sqlite3.connect(project.database)) as db, db:
        for table in snapshots.TABLES:
            db.execute(f"DROP TABLE {table}")
        info = json.loads(db.execute("SELECT info FROM git_scan").fetchone()[0])
        info.pop("format")
        info["signature"] = "old-version"
        db.execute("UPDATE git_scan SET info=?", (json.dumps(info),))
    assert status(project)["state"] == "stale"
    scan(project)
    assert compare(project)["state"] == "no_baseline"
    assert report(project, kind="module")["items"][0]["review"] == "accepted"
    assert project.read()["decisions"][0]["title"] == "API"


def test_failed_publish_and_linked_checkout(project, tmp_path, monkeypatch):
    root = project.directory
    (root / "a.py").write_bytes(b"pass")
    first = commit(root, "First")
    scan(project)
    (root / "a.py").rename(root / "b.py")
    second = commit(root, "Second")
    scan(project)
    before = compare(project)
    linked = tmp_path / "linked"
    git(root, "worktree", "add", "--detach", str(linked), first)
    other = replace(project, directory=linked, scope=resolve_git_project(linked))
    scan(other)
    assert not report(other, file="b.py")["lineage"]
    assert compare(other)["state"] == "no_baseline"
    (root / "c.py").write_bytes(b"pass")
    commit(root, "Third")
    original = snapshots.rotate

    def fail(*args):
        original(*args)
        raise RuntimeError("interrupted")

    monkeypatch.setattr(snapshots, "rotate", fail)
    with pytest.raises(RuntimeError, match="interrupted"):
        scan(project)
    git(root, "checkout", "--detach", second)
    assert compare(project) == before
