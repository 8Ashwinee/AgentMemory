import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.storage import (
    RevisionConflictError,
    add_decision,
    get_decision,
    initialize_storage,
    list_decision_revisions,
    search_decisions,
    update_decision,
)


def test_concurrent_writers_cannot_both_replace_the_same_revision(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    project_id = "project-a"
    with closing(sqlite3.connect(db_path)) as connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection, project_id=project_id, title="Original", body="Initial rationale"
        )
        connection.commit()

    barrier = Barrier(2)

    def update(title):
        with closing(sqlite3.connect(db_path)) as connection:
            current = get_decision(connection, project_id, decision_id, include_revision=True)
            assert current["revision"] == 1
            barrier.wait(timeout=5)
            try:
                update_decision(
                    connection, project_id=project_id, decision_id=decision_id,
                    title=title, body="Revised rationale", expected_revision=1,
                )
            except RevisionConflictError as error:
                assert "expected 1, current 2" in str(error)
                return False
            return True

    titles = ("WinnerCandidateAlpha", "WinnerCandidateBeta")
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(update, titles))
    assert sorted(outcomes) == [False, True]
    winner = titles[outcomes.index(True)]
    loser = titles[outcomes.index(False)]

    with closing(sqlite3.connect(db_path)) as connection:
        current = get_decision(connection, project_id, decision_id, include_revision=True)
        assert current["title"] == winner
        assert current["revision"] == 2
        assert list_decision_revisions(connection, project_id, decision_id) == [
            {"revision_number": 1, "title": "Original", "body": "Initial rationale"}
        ]
        assert search_decisions(connection, project_id=project_id, query=loser) == []
        assert search_decisions(connection, project_id=project_id, query=winner)[0]["id"] == decision_id


def test_cli_can_read_and_guard_a_legacy_decision(tmp_path):
    db_path = tmp_path / "legacy.sqlite3"
    with closing(sqlite3.connect(db_path)) as connection, connection:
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
            "INSERT INTO decisions VALUES (1, 'project-a', 'Original', 'Legacy decision')"
        )

    runner = CliRunner()
    scope = ["--db", str(db_path), "--project", "project-a", "--id", "1"]
    before = runner.invoke(app, ["get", *scope, "--show-revision"])
    assert before.exit_code == 0
    assert before.output.splitlines() == ["Revision: 1", "Original", "Legacy decision"]

    update = ["update", *scope, "--title", "Updated", "--body", "New rationale"]
    written = runner.invoke(app, [*update, "--expected-revision", "1"])
    assert written.exit_code == 0
    rejected = runner.invoke(app, [*update, "--expected-revision", "1"])
    assert rejected.exit_code == 1
    assert "expected 1, current 2" in rejected.output

    other = runner.invoke(app, [
        *update, "--expected-revision", "1", "--project", "project-b",
    ])
    assert other.exit_code == 1
    assert other.output.strip() == "Decision not found."

    after = runner.invoke(app, ["get", *scope, "--show-revision"])
    assert after.exit_code == 0
    assert after.output.splitlines() == ["Revision: 2", "Updated", "New rationale"]
