import sqlite3
import struct
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory import semantic
from agentmemory.cli import app
from agentmemory.storage import get_decision


@pytest.fixture
def memory(tmp_path, monkeypatch):
    database = tmp_path / "memory.sqlite3"
    runner = CliRunner()
    passages = []

    class Encoder:
        def encode(self, texts):
            passages.extend(text for text in texts if text.startswith("passage:"))
            return [
                (0, 1) if text.startswith(("passage: Updated", "query: updated")) else (1, 0)
                for text in texts
            ]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())

    def invoke(command, *args, project="a"):
        result = runner.invoke(app, [command, "--db", str(database), "--project", project, *args])
        assert result.exit_code == 0, result.output
        return result.output

    invoke("add", "--title", "Original", "--body", "First design.")
    invoke("add", "--title", "Unchanged", "--body", "Second design.")
    invoke("add", "--title", "Other project", "--body", "Separate design.", project="b")
    return database, invoke, passages


def _cache_rows(database):
    with closing(sqlite3.connect(database)) as connection:
        return connection.execute(
            "SELECT project_id, decision_id, model_key, vector FROM decision_embeddings ORDER BY decision_id"
        ).fetchall()


def test_search_caches_vectors_and_update_and_purge_invalidate_only_the_target(memory):
    database, invoke, passages = memory
    invoke("search", "--query", "Original")
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_schema WHERE name = 'decision_embeddings'"
        ).fetchone() is None
    original = invoke("search", "--semantic", "--query", "design")
    assert passages == ["passage: Original\nFirst design.", "passage: Unchanged\nSecond design."]
    before = _cache_rows(database)
    assert [(project, decision_id) for project, decision_id, _, _ in before] == [("a", 1), ("a", 2)]
    assert all(len(vector) == 8 for _, _, _, vector in before)

    passages.clear()
    assert invoke("search", "--semantic", "--query", "design") == original
    invoke("search", "--hybrid", "--query", "design")
    assert passages == []
    invoke("search", "--semantic", "--query", "design", project="b")
    unrelated = _cache_rows(database)[-1]
    assert unrelated[:2] == ("b", 3)

    invoke("update", "--id", "1", "--title", "Original", "--body", "First design.")
    assert _cache_rows(database) == [*before, unrelated]
    invoke("update", "--id", "1", "--title", "Updated", "--body", "New design.")
    assert _cache_rows(database) == [before[1], unrelated]
    passages.clear()
    refreshed = invoke("search", "--hybrid", "--query", "design")
    assert "Updated" in refreshed and "Original" not in refreshed
    assert passages == ["passage: Updated\nNew design."]
    updated = _cache_rows(database)[0]
    assert updated[:3] == before[0][:3]
    assert struct.unpack("<2f", updated[3]) == (0.0, 1.0)

    invoke("archive", "--id", "1")
    passages.clear()
    assert "Updated" in invoke("search", "--semantic", "--archived", "--query", "updated design")
    assert passages == []
    invoke("purge", "--id", "1", "--yes")
    assert _cache_rows(database) == [before[1], unrelated]


@pytest.mark.parametrize("action", ["update", "purge"])
def test_concurrent_change_does_not_reinsert_a_stale_vector(memory, monkeypatch, action):
    database, invoke, _ = memory

    class Encoder:
        def encode(self, texts):
            if texts[0].startswith("passage:"):
                if action == "update":
                    invoke("update", "--id", "1", "--title", "Updated", "--body", "New design.")
                else:
                    invoke("purge", "--id", "1", "--yes")
            return [(1, 0) for _ in texts]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())
    result = invoke("search", "--semantic", "--query", "design")
    assert "Original" not in result
    assert [decision_id for _, decision_id, _, _ in _cache_rows(database)] == [2]
    with closing(sqlite3.connect(database)) as connection:
        current = get_decision(connection, "a", 1)
        assert (current["title"] if current else None) == ("Updated" if action == "update" else None)


def test_search_recomputes_vectors_when_model_key_changes(memory, monkeypatch):
    database, invoke, passages = memory
    invoke("search", "--semantic", "--query", "design")
    before = _cache_rows(database)
    monkeypatch.setattr(semantic, "EMBEDDING_MODEL_KEY", "replacement-model")
    passages.clear()

    invoke("search", "--semantic", "--query", "design")

    assert len(passages) == 2
    assert {row[2] for row in before} != {"replacement-model"}
    assert {row[2] for row in _cache_rows(database)} == {"replacement-model"}


def test_search_still_returns_results_when_a_writer_holds_the_database(memory):
    database, invoke, _ = memory
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        assert "Original" in invoke("search", "--semantic", "--query", "design")
        assert writer.execute(
            "SELECT 1 FROM sqlite_schema WHERE name = 'decision_embeddings'"
        ).fetchone() is None

    assert "Original" in invoke("search", "--semantic", "--query", "design")
    assert len(_cache_rows(database)) == 2


def test_search_can_use_a_read_only_database(memory, monkeypatch):
    database, invoke, _ = memory
    real_connect = sqlite3.connect

    def connect(target, *args, **kwargs):
        if target == f"{database.as_uri()}?mode=rw":
            target = f"{database.as_uri()}?mode=ro"
        return real_connect(target, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", connect)
    before = database.read_bytes()

    assert "Original" in invoke("search", "--semantic", "--query", "design")
    assert database.read_bytes() == before
