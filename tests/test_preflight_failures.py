"""Failures must not manufacture project advice or leave half-written links."""
import sqlite3
from contextlib import closing

import pytest
from test_git_discovery import project as project
from test_preflight import populate

from agentmemory.git_intelligence.decision_links.service import change
from agentmemory.git_intelligence.preflight.service import analyze
from agentmemory.git_intelligence.reader import Reader, ScanError


def test_missing_commit_and_expired_reader(project):
    populate(project)
    reader = Reader(project.directory)
    reader.deadline = 0
    with pytest.raises(ScanError, match="Time limit"):
        reader.git("rev-parse", "HEAD")
    with pytest.raises(ScanError):
        change(project, action="add", decision_id=1, commit="0" * 40)
    with closing(sqlite3.connect(project.database)) as db, db:
        db.execute("INSERT INTO decision_commit_links VALUES (?,?,0,?,0)",
                   (db.execute("SELECT project_id FROM decisions").fetchone()[0], 1, "f" * 40))
    row = analyze(project, "preflight", files=["auth.py"])["items"][0]
    assert row["status"] == "needs_review" and "body" not in row


def test_locked_store_does_not_partially_write(project, monkeypatch):
    populate(project)
    connect = sqlite3.connect
    with closing(connect(project.database)) as writer:
        writer.execute("BEGIN EXCLUSIVE")
        monkeypatch.setattr(sqlite3, "connect", lambda *args, **kw: connect(*args, timeout=0, **kw))
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            change(project, action="add", decision_id=1, error_id=1)
        writer.rollback()
        assert not writer.execute("SELECT * FROM decision_error_links").fetchall()
