"""Upgrade a minimal decisions database and restore a scheduled snapshot."""

import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

from agentmemory.checkpoints import find_checkpoint, save_checkpoint
from agentmemory.dashboard import backups, schedule
from agentmemory.dashboard.data import Dashboard
from agentmemory.database.backup import copy_database
from agentmemory.database.store import register_git_project
from agentmemory.project import resolve_git_project
from agentmemory.storage import (
    get_decision, initialize_storage, list_decision_revisions, search_decisions, update_decision,
)


def test_legacy_upgrade_and_scheduled_restore(tmp_path, monkeypatch):
    monkeypatch.setattr(backups, "default_database_path", lambda: tmp_path / "default.db")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    scope = resolve_git_project(tmp_path)
    source = tmp_path / "legacy.db"
    original = tmp_path / "before.db"
    with closing(sqlite3.connect(source)) as db, db:
        db.execute("""CREATE TABLE decisions (
            id INTEGER PRIMARY KEY, project_id TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL
        )""")
        project = register_git_project(db, scope)
        db.executemany("INSERT INTO decisions VALUES (?, ?, ?, ?)", [
            (7, project, "Original", "Önceki"),
            (8, "beta", "Original", "Other project"),
        ])
    copy_database(source, original)
    with closing(sqlite3.connect(source)) as db, db:
        initialize_storage(db)
        initialize_storage(db)
        hits = search_decisions(db, project_id=project, query="Original")
        assert [row["id"] for row in hits] == [7]
        update_decision(db, project_id=project, decision_id=7, title="Revised", body="Current")
        saved = save_checkpoint(
            db, project_id=project, session_id=None, request_key="upgrade", git_commit=None,
            payload=dict(objective="Resume", completed=[], remaining=["Test"], blockers=[], decision_ids=[7]),
        )

    memory = Dashboard(tmp_path, scope, source)
    schedule.configure(memory, 24)
    assert schedule.run_due(memory)
    assert not schedule.run_due(memory)
    snapshot, = backups.storage_info(memory)["backups"]
    restored = Path(backups.restore_snapshot(memory, snapshot["id"])["path"])
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert get_decision(db, project, 7)["body"] == "Current"
        assert list_decision_revisions(db, project, 7) == [
            {"revision_number": 1, "title": "Original", "body": "Önceki"}
        ]
        assert find_checkpoint(db, project, checkpoint_id=saved.checkpoint_id) == saved
        assert find_checkpoint(db, "beta", checkpoint_id=saved.checkpoint_id) is None
        assert db.execute("SELECT id FROM decisions").fetchall() == [(7,)]
        assert not search_decisions(db, project_id=project, query="Original")
        assert search_decisions(db, project_id=project, query="Revised")[0]["id"] == 7

    with closing(sqlite3.connect(original)) as db:
        assert db.execute("SELECT body FROM decisions ORDER BY id").fetchall() == [
            ("Önceki",), ("Other project",)
        ]
