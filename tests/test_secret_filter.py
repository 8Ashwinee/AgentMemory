import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.secret_filter import SecretDetectedError, reject_secrets


@pytest.mark.parametrize("synthetic_secret", [
    "https://example.invalid/file?token=synthetic",
    "https://user:example@example.invalid/project",
    "ghp_" + "TestCredential" * 3,
    "sk-proj-" + "testtoken" * 4,
    "-----BEGIN OPENSSH PRIVATE KEY-----\n" + "QUFB" * 8,
    "-----BEGIN PRIVATE KEY-----\\n" + "QUFB" * 8,
    '"Authorization": "Bearer synthetic-only-bearer-token"',
    "APP_API_KEY=synthetic-test-value-42",
    "postgresql://synthetic-user:synthetic-password@localhost/test",
    "postgresql+asyncpg://demo:synthetic@localhost/example",
    "redis://:synthetic@localhost:6379/0",
    "mongodb+srv://demo:synthetic@example.invalid/",
    "mysql+pymysql://demo:synthetic@localhost/test",
])
def test_detects_synthetic_credentials_without_echoing_values(synthetic_secret):
    with pytest.raises(SecretDetectedError) as rejected:
        reject_secrets(synthetic_secret)
    assert "Potential secret detected." in str(rejected.value)
    assert synthetic_secret not in str(rejected.value)


def test_allows_documentation_without_credentials():
    reject_secrets(
        "The app reads an API key from the OS keychain.",
        "DATABASE_HOST=localhost",
        "postgresql://localhost/test",
        "redis://localhost:6379/0",
        "postgresql+asyncpg://demo@localhost/test",
        "Use the -----BEGIN PUBLIC KEY----- header.",
        "Use `API_KEY` as the environment variable name.",
    )


def test_cli_rejects_secret_before_decision_revision_or_index_write(tmp_path):
    database = tmp_path / "memory.sqlite3"
    runner = CliRunner()
    scope = ["--db", str(database), "--project", "project-a"]
    synthetic_secret = "ghp_" + "ExampleSecret" * 3
    rejected_add = runner.invoke(
        app, ["add", *scope, "--title", synthetic_secret, "--body", "Decision"]
    )
    assert rejected_add.exit_code == 2
    assert "Potential secret detected." in rejected_add.output
    assert synthetic_secret not in rejected_add.output

    saved = runner.invoke(app, ["add", *scope, "--title", "Use SQLite", "--body", "Store local data."])
    assert saved.exit_code == 0, saved.output
    rejected_update = runner.invoke(app, [
        "update", *scope, "--id", "1", "--expected-revision", "1",
        "--title", "Use something new", "--body", synthetic_secret,
    ])
    assert rejected_update.exit_code == 2
    assert synthetic_secret not in rejected_update.output
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT title, body FROM decisions").fetchall() == [
            ("Use SQLite", "Store local data."),
        ]
        assert connection.execute("SELECT COUNT(*) FROM decision_revisions").fetchone() == (0,)
        assert connection.execute(
            "SELECT COUNT(*) FROM decision_search WHERE decision_search MATCH ?",
            (synthetic_secret.removeprefix("ghp_"),),
        ).fetchone() == (0,)
    assert synthetic_secret.encode() not in database.read_bytes()
