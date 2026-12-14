import sqlite3
from contextlib import closing

from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.evidence import DecisionEvidence
from agentmemory.storage import add_decision, get_decision_evidence, initialize_storage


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


def test_unarchive_returns_decision_to_active_search_with_its_history(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    runner = CliRunner()

    def invoke(command, *args, project="project-a"):
        return runner.invoke(app, [command, "--db", str(db_path), "--project", project, *args])

    for _ in range(2):
        saved = invoke("add", "--title", "Original approach", "--body", "Draft rationale")
        assert saved.exit_code == 0 and saved.output.strip() == "Saved decision 1"
    assert invoke(
        "update", "--id", "1", "--title", "SQLite design", "--body", "Index project memory."
    ).exit_code == 0
    assert invoke("archive", "--id", "1").exit_code == 0

    query = ("--query", "SQLite")
    archived_search = invoke("search", *query, "--archived")
    assert archived_search.exit_code == 0, archived_search.output
    assert archived_search.output.splitlines() == ["1: SQLite design", "Index project memory."]
    assert invoke("search", *query).output.strip() == "No matching decisions."
    assert invoke("search", *query, "--archived", project="project-b").output.strip() == (
        "No matching decisions."
    )
    rejected = invoke("unarchive", "--id", "1", project="project-b")
    assert rejected.exit_code == 1
    assert rejected.output.strip() == "Decision not found."
    assert invoke("get", "--id", "1").exit_code == 1

    unarchived = invoke("unarchive", "--id", "1")
    assert unarchived.exit_code == 0, unarchived.output
    assert unarchived.output.strip() == "Unarchived decision 1"
    assert invoke("search", *query, "--archived").output.strip() == "No matching decisions."
    assert invoke("search", *query).output == archived_search.output
    assert invoke("get", "--id", "1", "--show-revision").output.splitlines() == [
        "Revision: 2", "SQLite design", "Index project memory.",
    ]
    assert invoke("history", "--id", "1").output.splitlines() == [
        "Revision 1: Original approach", "Draft rationale",
    ]
    repeated = invoke("unarchive", "--id", "1")
    assert repeated.exit_code == 0
    assert repeated.output.strip() == "Decision 1 is already active."

    assert invoke("purge", "--id", "1", "--yes").exit_code == 0
    assert invoke("unarchive", "--id", "1").exit_code == 1


def test_unarchive_retains_evidence(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    runner = CliRunner()
    args = ["--db", str(db_path), "--project", "project-a"]
    evidence = DecisionEvidence("a" * 40, (("design.md", "b" * 64),))
    with closing(sqlite3.connect(db_path)) as connection, connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection, project_id="project-a", title="Keep evidence", body="Source rationale.",
            evidence=evidence,
        )

    assert runner.invoke(app, ["archive", *args, "--id", str(decision_id)]).exit_code == 0
    assert runner.invoke(app, ["unarchive", *args, "--id", str(decision_id)]).exit_code == 0
    with closing(sqlite3.connect(db_path)) as connection:
        assert get_decision_evidence(connection, "project-a", decision_id) == evidence
