import sqlite3
from contextlib import closing

from typer.testing import CliRunner

from agentmemory.cli import app


def test_get_does_not_create_missing_database(tmp_path):
    db_path = tmp_path / "missing.sqlite3"

    result = CliRunner().invoke(
        app,
        ["get", "--db", str(db_path), "--project", "project-a", "--id", "1"],
    )

    assert result.exit_code == 1
    assert not db_path.exists()


def test_search_backfills_existing_database(tmp_path):
    db_path = tmp_path / "legacy database.sqlite3"
    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute(
            """
            CREATE TABLE decisions (
                id INTEGER PRIMARY KEY,
                project_id TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO decisions VALUES (?, ?, ?, ?)",
            (1, "project-a", "Use SQLite", "Keep memory local."),
        )
        connection.commit()

    runner = CliRunner()
    args = ["search", "--db", str(db_path), "--project", "project-a", "--query"]
    for _ in range(2):
        result = runner.invoke(app, [*args, "memory"])
        assert result.exit_code == 0
        assert result.output.splitlines() == ["1: Use SQLite", "Keep memory local."]

    result = runner.invoke(app, [*args, "***"])
    assert result.exit_code == 2
    assert "at least one letter or digit" in result.output


def test_search_does_not_create_missing_database(tmp_path):
    db_path = tmp_path / "missing.sqlite3"
    result = CliRunner().invoke(
        app,
        ["search", "--db", str(db_path), "--project", "project-a", "--query", "SQLite"],
    )

    assert result.exit_code == 1
    assert not db_path.exists()
