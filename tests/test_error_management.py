import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.database.project_backup import copy_project
from agentmemory.error_memory import ErrorConflict, save_error, search_errors
from agentmemory.secret_filter import SecretDetectedError


@pytest.fixture
def memory(tmp_path):
    return Dashboard(tmp_path, "alpha", tmp_path / "memory.db")


def original(record):
    return dict(id=record, originalError="SQLite busy\nline 12", originalSolution="Retry")


def test_cli_partial_edit_and_confirmed_delete(memory):
    runner = CliRunner()
    args = ["--db", str(memory.database), "--project", "alpha", "--id", "1"]
    assert runner.invoke(app, ["error-delete", *args, "--yes"]).exit_code == 1
    assert not memory.database.exists()
    memory.write("error", dict(error="SQLite busy\nline 12", solution="Retry"))
    assert runner.invoke(app, ["error-update", *args]).exit_code == 2
    assert runner.invoke(app, ["error-update", *args, "--solution", " Close writer "]).exit_code == 0
    assert memory.read()["errors"] == [dict(id=1, error="SQLite busy\nline 12", solution="Close writer")]
    assert runner.invoke(app, ["error-update", *args, "--error", "File locked"]).exit_code == 0
    assert not memory.related_errors("SQLite busy")
    assert memory.related_errors("File locked")[0]["solution"] == "Close writer"
    assert runner.invoke(app, ["error-delete", *args]).exit_code == 2
    assert len(memory.read()["errors"]) == 1
    assert runner.invoke(app, ["error-delete", *args, "--yes"]).exit_code == 0
    assert not memory.read()["errors"]
    assert not memory.related_errors("File locked")
    assert runner.invoke(app, ["error-delete", *args, "--yes"]).exit_code == 1


def test_dashboard_stale_writes_and_isolation(memory):
    record = memory.write("error", dict(error="SQLite busy\nline 12", solution="Retry"))
    other = Dashboard(memory.directory, "other", memory.database)
    fields = dict(**original(record), error="Timeout", solution="Check network")
    remove = dict(**original(record), confirm=True)
    for action, payload in [("error-update", fields), ("error-delete", remove)]:
        with pytest.raises(LookupError):
            other.write(action, payload)
    assert memory.write("error-update", fields) == record
    for action, payload in [("error-update", fields), ("error-delete", remove)]:
        with pytest.raises(ErrorConflict):
            memory.write(action, payload)
    assert memory.read()["errors"] == [dict(id=record, error="Timeout", solution="Check network")]


def test_invalid_edits_and_unconfirmed_delete_are_atomic(memory):
    record = memory.write("error", dict(error="SQLite busy\nline 12", solution="Retry"))
    duplicate = dict(error="Timeout", solution="Check network")
    memory.write("error", duplicate)
    before = memory.read()["errors"]
    with pytest.raises(ErrorConflict):
        memory.write("error-update", {**original(record), **duplicate})
    with pytest.raises(SecretDetectedError):
        memory.write("error-update", dict(**original(record), error="Busy", solution="api_key=synthetic-test-value-42"))
    for message in (" ", "x" * 1025, None):
        with pytest.raises(ValueError):
            memory.write("error-update", dict(**original(record), error=message, solution="Retry"))
    for confirm in (False, 1, "yes"):
        with pytest.raises(ValueError):
            memory.write("error-delete", dict(**original(record), confirm=confirm))
    assert memory.read()["errors"] == before


def test_legacy_table_and_snapshot_never_recycle_deleted_id(memory, tmp_path):
    with closing(sqlite3.connect(memory.database)) as db, db:
        db.execute("""CREATE TABLE error_memory(id INTEGER PRIMARY KEY, project_id TEXT NOT NULL,
                   error TEXT NOT NULL, solution TEXT NOT NULL, UNIQUE(project_id, error, solution))""")
        db.execute("INSERT INTO error_memory VALUES (7, 'alpha', ?, 'Retry')", ("SQLite busy\nline 12",))
    memory.write("error-delete", dict(**original(7), confirm=True))
    path = tmp_path / "snapshot.db"
    with closing(sqlite3.connect(memory.database)) as db:
        copy_project(db, "alpha", path)
    for database in (path, memory.database):
        with closing(sqlite3.connect(database)) as db, db:
            assert not search_errors(db, "alpha")
            new = save_error(db, "alpha", "New", "Retry")
            assert new > 7
            assert save_error(db, "alpha", "New", "Retry") == new
