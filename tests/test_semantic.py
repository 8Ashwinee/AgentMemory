import hashlib
import os
import socket
import sqlite3
from contextlib import closing
from io import BytesIO

import pytest
from typer.testing import CliRunner

from agentmemory import semantic
from agentmemory.cli import app
from agentmemory.storage import add_decision, archive_decision, initialize_storage


class Vector(tuple):
    def __matmul__(self, other):
        return sum(left * right for left, right in zip(self, other, strict=True))


def test_semantic_search_ranks_paraphrases_and_preserves_scope(tmp_path, monkeypatch):
    db = tmp_path / "memory.sqlite3"
    with closing(sqlite3.connect(db)) as connection:
        initialize_storage(connection)
        with connection:
            expected = add_decision(
                connection, project_id="a", title="SQLite storage", body="Persist decisions to disk."
            )
            add_decision(connection, project_id="a", title="Button colors", body="Use a dark palette.")
            archived = add_decision(connection, project_id="a", title="Archived", body="Old decision.")
            add_decision(connection, project_id="b", title="Private", body="Another project's decision.")
        archive_decision(connection, project_id="a", decision_id=archived)

    seen = []

    class Encoder:
        def encode(self, texts):
            seen.extend(texts)
            return [
                Vector((1, 0)) if text.startswith(("query:", "passage: SQLite")) else Vector((0, 1))
                for text in texts
            ]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())
    runner = CliRunner()
    args = ["search", "--db", str(db), "--project", "a", "--query", "Çalışma geçmişi nasıl saklanır?"]
    lexical = runner.invoke(app, args)
    assert lexical.exit_code == 0 and lexical.output.strip() == "No matching decisions."
    assert seen == []
    before = db.read_bytes()

    result = runner.invoke(app, [*args, "--semantic", "--limit", "1"])
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == [f"{expected}: SQLite storage", "Persist decisions to disk."]
    assert seen == [
        "query: Çalışma geçmişi nasıl saklanır?",
        "passage: SQLite storage\nPersist decisions to disk.",
        "passage: Button colors\nUse a dark palette.",
    ]
    seen.clear()
    archived_result = runner.invoke(app, [*args, "--semantic", "--archived"])
    assert archived_result.exit_code == 0, archived_result.output
    assert archived_result.output.splitlines() == [f"{archived}: Archived", "Old decision."]
    assert seen[1:] == ["passage: Archived\nOld decision."]
    assert db.read_bytes() == before

    with closing(sqlite3.connect(db)) as connection, connection:
        add_decision(
            connection, project_id="a", title="Use a file", body="First recommendation.",
            decision_key="storage.engine", decision_value="sqlite",
        )
        add_decision(
            connection, project_id="a", title="Use a service", body="Second recommendation.",
            decision_key="storage.engine", decision_value="postgres",
        )
    conflicted = runner.invoke(app, [*args, "--semantic"])
    assert conflicted.exit_code == 0, conflicted.output
    assert conflicted.output.count("Needs review.") == 2
    assert "First recommendation." not in conflicted.output
    assert "Second recommendation." not in conflicted.output


@pytest.mark.parametrize("hybrid", [False, True])
def test_model_search_does_not_return_a_decision_archived_during_encoding(tmp_path, monkeypatch, hybrid):
    db = tmp_path / "memory.sqlite3"
    with closing(sqlite3.connect(db)) as connection:
        initialize_storage(connection)
        with connection:
            decision_id = add_decision(connection, project_id="a", title="Database", body="Local storage.")

    class Encoder:
        def encode(self, texts):
            if texts[0].startswith("passage:"):
                with closing(sqlite3.connect(db, timeout=0)) as writer:
                    archive_decision(writer, project_id="a", decision_id=decision_id)
            return [Vector((1,)) for _ in texts]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())
    assert semantic.semantic_search(f"{db.as_uri()}?mode=ro", "a", "database", 1, hybrid=hybrid) == []


def test_hybrid_search_fuses_both_rankings_without_duplicates_or_scope_leaks(tmp_path, monkeypatch):
    db = tmp_path / "hybrid.sqlite3"
    with closing(sqlite3.connect(db)) as connection:
        initialize_storage(connection)
        with connection:
            literal = add_decision(
                connection, project_id="a", title="SQLITE_BUSY SQLITE_BUSY SQLITE_BUSY", body="Exact error."
            )
            paraphrase = add_decision(
                connection, project_id="a", title="Retry a locked writer", body="Wait and try again."
            )
            shared = add_decision(
                connection, project_id="a", title="Database writes", body="Retry SQLITE_BUSY after a delay."
            )
            for index in range(20):
                add_decision(connection, project_id="a", title=f"Button colors {index}", body="Adjust contrast.")
            archived = add_decision(connection, project_id="a", title="SQLITE_BUSY archived", body="Old hint.")
            add_decision(connection, project_id="b", title="SQLITE_BUSY foreign", body="Private hint.")
        archive_decision(connection, project_id="a", decision_id=archived)

    class Encoder:
        def encode(self, texts):
            assert all("foreign" not in text for text in texts)
            scores = {
                "query: SQLITE_BUSY": 1,
                "passage: Retry a locked writer": 1,
                "passage: Database writes": 0.9,
                "passage: SQLITE_BUSY SQLITE_BUSY SQLITE_BUSY": 0,
            }
            return [
                Vector((scores.get(text.split("\n", 1)[0], 0.5),))
                for text in texts
            ]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())
    runner = CliRunner()
    args = ["search", "--db", str(db), "--project", "a", "--query", "SQLITE_BUSY"]
    lexical = runner.invoke(app, [*args, "--limit", "1"])
    meaning = runner.invoke(app, [*args, "--semantic", "--limit", "1"])
    hybrid = runner.invoke(app, [*args, "--hybrid", "--limit", "3"])
    assert lexical.exit_code == meaning.exit_code == hybrid.exit_code == 0
    assert lexical.output.startswith(f"{literal}:")
    assert meaning.output.startswith(f"{paraphrase}:")
    assert [line.split(":")[0] for line in hybrid.output.splitlines()[::2]] == [
        str(shared), str(literal), str(paraphrase),
    ]
    archived_only = runner.invoke(app, [*args, "--hybrid", "--archived"])
    assert archived_only.exit_code == 0, archived_only.output
    assert archived_only.output.splitlines()[::2] == [f"{archived}: SQLITE_BUSY archived"]
    assert runner.invoke(app, [*args, "--semantic", "--hybrid"]).exit_code == 2


def test_hybrid_search_backfills_legacy_fts_and_handles_queries_without_words(tmp_path, monkeypatch):
    db = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.execute(
            "CREATE TABLE decisions (id INTEGER PRIMARY KEY, project_id TEXT, title TEXT, body TEXT)"
        )
        connection.execute("INSERT INTO decisions VALUES (1, 'a', 'Operator', 'Use ++ for increments.')")

    class Encoder:
        def encode(self, texts):
            return [Vector((1,)) for _ in texts]

    monkeypatch.setattr(semantic, "_load_encoder", lambda _: Encoder())
    runner = CliRunner()
    args = ["search", "--db", str(db), "--project", "a", "--hybrid", "--query"]
    for query in ("Operator", "++", " ".join(["Operator"] * 35)):
        result = runner.invoke(app, [*args, query])
        assert result.exit_code == 0, result.output
        assert result.output.startswith("1: Operator")
    with closing(sqlite3.connect(db)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (1,)


def test_setup_checks_artifact_hash_before_publishing_and_reuses_valid_files(tmp_path, monkeypatch):
    content = b"test model bytes"
    name = "test-model.onnx"
    digest = hashlib.sha256(content).hexdigest()
    monkeypatch.setenv("AGENTMEMORY_MODEL_DIR", str(tmp_path))
    monkeypatch.setattr(semantic, "ARTIFACTS", {name: digest})
    downloads = []

    def download(url, *, timeout):
        downloads.append(url)
        return BytesIO(b"damaged content" if len(downloads) == 1 else content)

    monkeypatch.setattr(semantic, "urlopen", download)
    runner = CliRunner()
    failed = runner.invoke(app, ["semantic-setup"])
    assert failed.exit_code == 1
    assert "SHA-256" in failed.output
    assert not list(tmp_path.iterdir())
    for _ in range(2):
        result = runner.invoke(app, ["semantic-setup"])
        assert result.exit_code == 0, result.output
    assert (tmp_path / name).read_bytes() == content
    assert downloads == [f"{semantic.MODEL_URL}/{name}"] * 2


@pytest.mark.skipif(
    os.environ.get("AGENTMEMORY_TEST_SEMANTIC") != "1", reason="Requires optional local model files."
)
def test_real_model_finds_english_and_turkish_paraphrases_offline(tmp_path, monkeypatch):
    db = tmp_path / "memory.sqlite3"
    with closing(sqlite3.connect(db)) as connection:
        initialize_storage(connection)
        with connection:
            for title, body in [
                ("Persistent decision memory", "Keep previous choices on disk across restarts so subsequent coding sessions can recover them."),
                ("Dark color palette", "Change button shades to improve contrast."),
                ("Package dependencies", "Resolve tool versions from the lockfile."),
            ]:
                add_decision(connection, project_id="a", title=title, body=body)

    def deny_network(*args, **kwargs):
        raise AssertionError("Semantic inference attempted a network connection.")

    monkeypatch.setattr(socket.socket, "connect", deny_network)
    runner = CliRunner()
    for query in (
        "How can I pick up where I left off after closing the app?",
        "Bir kodlama oturumunu kapattıktan sonra daha önce alınan kararları nasıl geri getirebilirim?",
    ):
        args = ["search", "--db", str(db), "--project", "a", "--query", query, "--limit", "1"]
        lexical = runner.invoke(app, args)
        assert lexical.exit_code == 0 and lexical.output.strip() == "No matching decisions."
        ranked = runner.invoke(app, [*args, "--semantic"])
        assert ranked.exit_code == 0, ranked.output
        assert ranked.output.splitlines()[0] == "1: Persistent decision memory"
        hybrid = runner.invoke(app, [*args, "--hybrid"])
        assert hybrid.exit_code == 0, hybrid.output
        assert hybrid.output == ranked.output
