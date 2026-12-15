import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from agentmemory.checkpoints import find_checkpoint, save_checkpoint
from agentmemory.conflicts import get_position
from agentmemory.dashboard.backups import restore_snapshot, storage_info
from agentmemory.dashboard.data import Dashboard
from agentmemory.database.backup import DatabaseCopyError
from agentmemory.database.embeddings import CachedEmbedding, read_embeddings, save_embeddings
from agentmemory.database.store import find_git_project_id, register_git_project
from agentmemory.error_memory import save_error, search_errors
from agentmemory.evidence import DecisionEvidence
from agentmemory.project import GitProject
from agentmemory.storage import (
    add_decision, archive_decision, get_decision, get_decision_evidence,
    initialize_storage, list_decision_revisions, search_decisions, update_decision,
)


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setattr("agentmemory.dashboard.backups.default_database_path", lambda: tmp_path / "local.db")
    return Dashboard(tmp_path, "alpha", tmp_path / "shared.db")


def test_project_snapshot_preserves_history_without_other_projects(memory, monkeypatch):
    git = GitProject("sample/.git", "device", "inode")
    monkeypatch.setattr("agentmemory.dashboard.data.resolve_git_project", lambda path: git)
    dashboard = Dashboard(memory.directory, git, memory.database)
    evidence = DecisionEvidence("a" * 40, (("design.md", "b" * 64),))
    vector = CachedEmbedding(b"fingerprint", b"vector")
    with closing(sqlite3.connect(memory.database)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        initialize_storage(connection)
        with connection:
            project = register_git_project(connection, git)
            add_decision(connection, project_id="alpha", title="PRIVATE_OTHER_PROJECT", body="Other")
            save_error(connection, "alpha", "PRIVATE_OTHER_PROJECT", "Other")
            record = add_decision(connection, project_id=project, title="Original", body="Old",
                                  evidence=evidence, decision_key="engine", decision_value="sqlite")
            archived = add_decision(connection, project_id=project, title="Retired", body="Archived")
        archive_decision(connection, project_id=project, decision_id=archived)
        update_decision(connection, project_id=project, decision_id=record, title="Current", body="Türkçe")
        with connection:
            save_error(connection, project, "Busy", "Retry")
            checkpoint = save_checkpoint(
                connection, project_id=project, session_id=None, git_commit=evidence.commit,
                request_key="test", payload=dict(objective="Recover", completed=[], remaining=[],
                                                blockers=[], decision_ids=[record]),
            )
        save_embeddings(memory.database, project, "model", [(record, "Current", "Türkçe", vector)])
        info = storage_info(dashboard, create=True)
        assert info["usage"]["decisions"] == {"count": 2, "bytes": len("CurrentTürkçeRetiredArchived".encode())}
        assert info["usage"]["decision_embeddings"]["bytes"] == len(vector.vector)
        assert info["usage"]["session_checkpoints"]["count"] == 1
        identifier = info["backups"][0]["id"]
        assert storage_info(memory)["backups"] == []
        with pytest.raises(DatabaseCopyError):
            restore_snapshot(memory, identifier)
        update_decision(connection, project_id=project, decision_id=record, title="Later", body="Changed")
        restored = Path(restore_snapshot(dashboard, identifier)["path"])
        assert get_decision(connection, project, record)["title"] == "Later"
    assert b"PRIVATE_OTHER_PROJECT" not in restored.read_bytes()
    with closing(sqlite3.connect(restored)) as connection:
        assert find_git_project_id(connection, git) == project
        assert get_decision(connection, project, archived, archived=True)["title"] == "Retired"
        assert list_decision_revisions(connection, project, record)[0]["title"] == "Original"
        assert get_position(connection, project, record).value == "sqlite"
        assert get_decision_evidence(connection, project, record, revision_number=1) == evidence
        assert find_checkpoint(connection, project, checkpoint_id=checkpoint.checkpoint_id) == checkpoint
        assert search_errors(connection, project)[0]["solution"] == "Retry"
        assert read_embeddings(connection, project, "model")[record] == vector
        assert search_decisions(connection, project_id=project, query="Current")[0]["id"] == record


def test_restore_without_live_database_and_reject_corruption(memory):
    with pytest.raises(DatabaseCopyError):
        storage_info(memory, create=True)
    assert not memory.database.exists()
    memory.write("add", {"title": "Example", "body": "Local"})
    info = storage_info(memory, create=True)
    identifier = info["backups"][0]["id"]
    memory.database.rename(memory.database.with_suffix(".original"))
    assert storage_info(memory)["backups"][0]["id"] == identifier
    output = Path(restore_snapshot(memory, identifier)["path"])
    assert output.exists() and not memory.database.exists()
    with pytest.raises(ValueError):
        restore_snapshot(memory, "../outside")
    directory = Path(info["directory"])
    (directory / f"{identifier}.sqlite3").write_bytes(b"corrupt")
    with pytest.raises(sqlite3.DatabaseError):
        restore_snapshot(memory, identifier)
    assert list(directory.glob("restored-*")) == [output]
