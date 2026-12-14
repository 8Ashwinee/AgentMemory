import sqlite3
from contextlib import closing

from typer.testing import CliRunner

from agentmemory.cli import app


def test_conflicts_are_scoped_and_track_current_decision_positions(tmp_path):
    database = tmp_path / "memory.sqlite3"
    runner = CliRunner()

    def invoke(command, *args, project="project-a", code=0):
        result = runner.invoke(app, [command, "--db", str(database), "--project", project, *args])
        assert result.exit_code == code, result.output
        return result.output

    invoke("add", "--title", "WAL storage", "--body", "Keep project memory local.")
    invoke(
        "update", "--id", "1", "--title", "WAL storage", "--body", "Keep project memory local.",
        "--key", " Database.Engine ", "--value", " SQLite ",
    )
    invoke(
        "add", "--title", "Another local record", "--body", "Use a file.",
        "--key", "database.engine", "--value", "SQLITE",
    )
    invoke(
        "add", "--title", "Another project", "--body", "Use a service.",
        "--key", "database.engine", "--value", "postgres", project="project-b",
    )
    assert invoke("conflicts").strip() == "No conflicting decisions."

    invoke(
        "add", "--title", "Remote service", "--body", "Use a database service.",
        "--key", "database.engine", "--value", "postgres",
    )
    report = invoke("conflicts", "--key", "DATABASE.ENGINE")
    assert report.splitlines() == [
        "Conflicting values for database.engine",
        "  Decision 1: 'sqlite'",
        "  Decision 2: 'sqlite'",
        "  Decision 4: 'postgres'",
    ]
    assert invoke("conflicts", project="project-b").strip() == "No conflicting decisions."
    result = invoke("search", "--query", "WAL")
    assert "Conflicting decision 4" in result
    assert "Keep project memory local." not in result
    assert "Needs review" in invoke("get", "--id", "1")

    invoke("archive", "--id", "4")
    assert invoke("conflicts").strip() == "No conflicting decisions."
    invoke("unarchive", "--id", "4")
    assert invoke("conflicts") == report
    invoke(
        "update", "--id", "4", "--title", "Local service", "--body", "Use the shared file.",
        "--value", "sqlite", "--expected-revision", "1",
    )
    assert invoke("conflicts").strip() == "No conflicting decisions."
    assert "database.engine = postgres" in invoke("history", "--id", "4")
    assert "database.engine = sqlite" in invoke("get", "--id", "4")

    invoke("purge", "--id", "4", "--yes")
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM decision_positions WHERE decision_id = 4"
        ).fetchone() == (0,)


def test_position_validation_does_not_write_or_expose_secrets(tmp_path):
    database = tmp_path / "memory.sqlite3"
    runner = CliRunner()
    args = ["--db", str(database), "--project", "a"]
    fields = ["--title", "Database", "--body", "Use local storage."]
    secret = "ghp_" + "SampleCredential" * 3
    request = ["add", *args, *fields, "--key", "database.engine"]
    missing = runner.invoke(app, request)
    rejected = runner.invoke(app, [*request, "--value", secret])
    assert missing.exit_code == rejected.exit_code == 2
    assert secret not in rejected.output
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM decisions").fetchone() == (0,)

    added = runner.invoke(app, [*request, "--value", "sqlite"])
    assert added.exit_code == 0, added.output
    changed_key = runner.invoke(app, [
        "update", *args, *fields, "--id", "1", "--key", "other.engine", "--value", "postgres",
    ])
    assert changed_key.exit_code == 2
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT COUNT(*) FROM decision_revisions").fetchone() == (0,)
        assert connection.execute("SELECT decision_key, decision_value FROM decision_positions").fetchall() == [
            ("database.engine", "sqlite"),
        ]


def test_conflict_report_reads_an_older_database_without_migrating(tmp_path):
    database = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        connection.execute(
            "CREATE TABLE decisions (id INTEGER PRIMARY KEY, project_id TEXT, title TEXT, body TEXT)"
        )
        with connection:
            connection.execute("INSERT INTO decisions VALUES (1, 'a', 'Database', 'Use SQLite')")
    before = database.read_bytes()

    result = CliRunner().invoke(app, ["conflicts", "--db", str(database), "--project", "a"])

    assert result.exit_code == 0, result.output
    assert result.output.strip() == "No conflicting decisions."
    assert database.read_bytes() == before
