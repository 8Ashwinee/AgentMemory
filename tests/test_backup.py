import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.checkpoints import find_checkpoint, save_checkpoint
from agentmemory.cli import app
from agentmemory.database.store import find_git_project_id, register_git_project
from agentmemory.evidence import DecisionEvidence
from agentmemory.project import GitProject
from agentmemory.storage import (
    add_decision,
    archive_decision,
    get_decision,
    get_decision_evidence,
    initialize_storage,
    list_decision_revisions,
    search_decisions,
    update_decision,
)


def test_backup_and_restore_preserve_the_committed_wal_snapshot(tmp_path):
    source = tmp_path / "memory #1.sqlite3"
    backup = tmp_path / "backup #1.sqlite3"
    restored = tmp_path / "restored.sqlite3"
    project = GitProject(str(tmp_path / ".git"), "device", "inode")
    evidence = DecisionEvidence("a" * 40, (("design.md", "b" * 64),))
    runner = CliRunner()

    with closing(sqlite3.connect(source)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        connection.execute("PRAGMA wal_autocheckpoint=0")
        initialize_storage(connection)
        with connection:
            project_id = register_git_project(connection, project)
            decision_id = add_decision(
                connection, project_id=project_id, title="Original decision",
                body="Original rationale", evidence=evidence,
            )
            archived_id = add_decision(
                connection, project_id="other", title="Retired decision", body="Old approach",
            )
        update_decision(
            connection, project_id=project_id, decision_id=decision_id,
            title="SQLite snapshot", body="Restore the working context.",
        )
        with connection:
            checkpoint = save_checkpoint(
                connection, project_id=project_id, request_key="backup-test", session_id=None,
                git_commit=evidence.commit,
                payload={
                    "objective": "Verify restore", "completed": [], "remaining": [],
                    "blockers": [], "decision_ids": [decision_id],
                },
            )
        archive_decision(connection, project_id="other", decision_id=archived_id)
        assert source.with_name(source.name + "-wal").stat().st_size > 32

        result = runner.invoke(
            app, ["backup", "--output", str(backup)], env={"AGENTMEMORY_DB": str(source)}
        )
        assert result.exit_code == 0, result.output
        assert not backup.with_name(backup.name + "-wal").exists()

        update_decision(
            connection, project_id=project_id, decision_id=decision_id,
            title="Later edit", body="Added after the backup.",
        )
        result = runner.invoke(app, ["restore", "--from", str(backup), "--db", str(restored)])
        assert result.exit_code == 0, result.output
        assert get_decision(connection, project_id, decision_id)["title"] == "Later edit"

    with closing(sqlite3.connect(restored)) as connection:
        assert find_git_project_id(connection, project) == project_id
        record = get_decision(connection, project_id, decision_id)
        assert (record["title"], record["body"]) == ("SQLite snapshot", "Restore the working context.")
        assert list_decision_revisions(connection, project_id, decision_id) == [
            {"revision_number": 1, "title": "Original decision", "body": "Original rationale"},
        ]
        assert get_decision_evidence(connection, project_id, decision_id, revision_number=1) == evidence
        assert get_decision(connection, "other", archived_id) is None
        assert list_decision_revisions(connection, "other", archived_id) == []
        assert find_checkpoint(connection, project_id, checkpoint_id=checkpoint.checkpoint_id) == checkpoint
        matches = search_decisions(connection, project_id=project_id, query="snapshot")
        assert [match["id"] for match in matches] == [decision_id]
        assert search_decisions(connection, project_id="other", query="snapshot") == []


@pytest.mark.parametrize("command,input_flag,output_flag", [
    ("backup", "--db", "--output"),
    ("restore", "--from", "--db"),
])
def test_database_copy_refuses_to_overwrite(command, input_flag, output_flag, tmp_path):
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "existing.sqlite3"
    with closing(sqlite3.connect(source)) as connection:
        initialize_storage(connection)
    destination.write_bytes(b"existing file")

    result = CliRunner().invoke(app, [command, input_flag, str(source), output_flag, str(destination)])

    assert result.exit_code == 1
    assert "already exists" in result.output
    assert destination.read_bytes() == b"existing file"


@pytest.mark.parametrize("invalid_source", ["missing", "malformed", "unrelated"])
def test_restore_does_not_publish_an_invalid_database(invalid_source, tmp_path):
    source = tmp_path / "backup.sqlite3"
    restored = tmp_path / "restored.sqlite3"
    if invalid_source == "malformed":
        source.write_bytes(b"invalid database" * 128)
    if invalid_source == "unrelated":
        with closing(sqlite3.connect(source)) as connection:
            connection.execute("CREATE TABLE unrelated (id INTEGER)")

    result = CliRunner().invoke(app, ["restore", "--from", str(source), "--db", str(restored)])

    assert result.exit_code == 1
    assert "Database copy failed" in result.output
    assert not restored.exists()
    assert list(tmp_path.iterdir()) == ([] if invalid_source == "missing" else [source])
