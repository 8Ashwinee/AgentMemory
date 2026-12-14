import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.evidence import DecisionEvidence
from agentmemory.storage import (
    add_decision,
    archive_decision,
    get_decision,
    get_decision_evidence,
    initialize_storage,
    list_decision_revisions,
    purge_decision,
    update_decision,
)


@pytest.fixture
def archived_decision(tmp_path):
    database = tmp_path / "memory.sqlite3"
    evidence = DecisionEvidence("a" * 40, (("design.md", "b" * 64),))
    with closing(sqlite3.connect(database)) as connection:
        initialize_storage(connection)
        unaffected_id = add_decision(
            connection, project_id="other", title="Keep this record", body="Unrelated"
        )
        decision_id = add_decision(
            connection, project_id="project-a", title="Old rationale", body="Original",
            evidence=evidence,
        )
        connection.commit()
        update_decision(
            connection, project_id="project-a", decision_id=decision_id,
            title="PurgeMarker", body="Current rationale",
        )
        archive_decision(connection, project_id="project-a", decision_id=decision_id)
    return database, decision_id, unaffected_id


def test_purge_requires_confirmation_and_removes_only_the_scoped_decision(archived_decision):
    database, decision_id, unaffected_id = archived_decision
    runner = CliRunner()
    args = ["purge", "--db", str(database), "--id", str(decision_id)]

    unconfirmed = runner.invoke(app, [*args, "--project", "project-a"])
    assert unconfirmed.exit_code == 2
    assert "--yes" in unconfirmed.output
    foreign = runner.invoke(app, [*args, "--project", "other", "--yes"])
    assert foreign.exit_code == 1
    assert foreign.output.strip() == "Decision not found."

    with closing(sqlite3.connect(database)) as connection:
        assert list_decision_revisions(connection, "project-a", decision_id)
        assert get_decision_evidence(connection, "project-a", decision_id, revision_number=1)
        assert connection.execute(
            "SELECT rowid FROM decision_search WHERE decision_search MATCH 'PurgeMarker'"
        ).fetchall() == [(decision_id,)]

    deleted = runner.invoke(app, [*args, "--project", "project-a", "--yes"])
    assert deleted.exit_code == 0, deleted.output
    assert deleted.output.strip() == f"Purged decision {decision_id}"
    repeated = runner.invoke(app, [*args, "--project", "project-a", "--yes"])
    assert repeated.exit_code == 1

    with closing(sqlite3.connect(database)) as connection:
        assert list_decision_revisions(connection, "project-a", decision_id) is None
        for table in ("decision_revisions", "decision_evidence", "decision_archives"):
            assert connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == (0,)
        assert connection.execute(
            "SELECT rowid FROM decision_search WHERE decision_search MATCH 'PurgeMarker'"
        ).fetchall() == []
        assert get_decision(connection, "other", unaffected_id)["title"] == "Keep this record"
        with pytest.raises(sqlite3.IntegrityError, match="Decision ID is reserved"):
            connection.execute(
                "INSERT INTO decisions (project_id, title, body) VALUES (?, ?, ?)",
                ("project-a", "Old client insert", "Cannot reuse a purged ID"),
            )
        replacement_id = add_decision(
            connection, project_id="project-a", title="Replacement decision", body="New rationale"
        )
        assert replacement_id > decision_id


def test_failed_purge_rolls_back_dependents_and_id_floor(archived_decision):
    database, decision_id, _ = archived_decision
    with closing(sqlite3.connect(database)) as connection:
        initialize_storage(connection)
        connection.execute(
            """
            CREATE TRIGGER fail_purge BEFORE DELETE ON decisions
            BEGIN
                SELECT RAISE(ABORT, 'Simulated deletion failure');
            END
            """
        )
        with pytest.raises(sqlite3.IntegrityError, match="Simulated deletion failure"):
            purge_decision(connection, project_id="project-a", decision_id=decision_id)

        assert list_decision_revisions(connection, "project-a", decision_id)
        assert get_decision_evidence(connection, "project-a", decision_id, revision_number=1)
        assert connection.execute("SELECT COUNT(*) FROM decision_archives").fetchone() == (1,)
        assert connection.execute("SELECT COUNT(*) FROM decision_id_floor").fetchone() == (0,)
        assert connection.execute(
            "SELECT rowid FROM decision_search WHERE decision_search MATCH 'PurgeMarker'"
        ).fetchall() == [(decision_id,)]
