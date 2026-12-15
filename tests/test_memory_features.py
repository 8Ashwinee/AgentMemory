import sqlite3
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.checkpoints import save_checkpoint
from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.database.store import register_git_project
from agentmemory.project import GitProject
from agentmemory.secret_filter import SecretDetectedError
from agentmemory.storage import RevisionConflictError, add_decision, initialize_storage, search_decisions


def test_resolve_keeps_matching_values_and_rechecks_versions(tmp_path):
    dashboard = Dashboard(tmp_path, "one", tmp_path / "memory.db")
    with closing(sqlite3.connect(dashboard.database)) as connection, connection:
        initialize_storage(connection)
        for index, value in enumerate(("sqlite", "sqlite", "json", "xml")):
            add_decision(connection, project_id="one", title=str(index), body="Storage",
                         decision_key="store", decision_value=value)
        add_decision(connection, project_id="other", title="Other", body="Storage",
                     decision_key="store", decision_value="redis")
    choices = dashboard.read()["decisions"]
    fields = dict(id="1", key="store", versions={item["id"]: item["revision"] for item in choices})
    dashboard.write("update", dict(id="3", revision=1, title="Updated", body="Storage"))
    with pytest.raises(RevisionConflictError):
        dashboard.write("resolve", fields)
    assert all(item["conflict"] for item in dashboard.read()["decisions"])
    fields["versions"]["3"] = 2
    assert dashboard.write("resolve", fields) == 2
    result = dashboard.read()["decisions"]
    assert {item["id"] for item in result if item["archived"]} == {"3", "4"}
    assert not any(item["conflict"] for item in result)
    assert dashboard.read(3)[0]["title"] == "2"
    dashboard.write("restore", {"id": "3"})
    assert any(item["conflict"] for item in dashboard.read()["decisions"])
    assert not Dashboard(tmp_path, "other", dashboard.database).read()["decisions"][0]["archived"]


def test_errors_shared_between_dashboard_and_cli_without_leaking_projects(tmp_path):
    memory = Dashboard(tmp_path, "alpha", tmp_path / "memory.db")
    args = ["--db", str(memory.database), "--project", "alpha"]
    runner = CliRunner()
    fields = {"error": "SQLite busy", "solution": "Close the second writer"}
    assert memory.write("error", fields) == 1
    result = runner.invoke(app, ["error-add", *args, "--error", fields["error"], "--solution", fields["solution"]])
    assert result.exit_code == 0 and len(memory.read()["errors"]) == 1
    assert fields["solution"] in runner.invoke(app, ["error-search", *args, "--query", "BUSY close"]).output
    assert Dashboard(tmp_path, "beta", memory.database).read()["errors"] == []
    with pytest.raises(SecretDetectedError):
        memory.write("error", dict(error="Failure", solution="api_key=synthetic-test-value-42"))
    assert len(memory.read()["errors"]) == 1


def test_error_similarity_keeps_codes_and_scope_and_skips_self(tmp_path):
    memory = Dashboard(tmp_path, "alpha", tmp_path / "memory.db")
    message = "HTTP 403 access denied at line 42"
    first = memory.write("error", dict(error=message, solution="Check permissions"))
    memory.write("error", dict(error="HTTP 404 access denied at line 42", solution="Other code"))
    memory.write("error", dict(error="HTTP 403 access denied at line 9", solution="Check role"))
    memory.write("error", dict(error="Something else", solution=message))
    Dashboard(tmp_path, "beta", memory.database).write("error", dict(error=message, solution="Other project"))
    assert [item["solution"] for item in memory.related_errors(message, first)] == ["Check role"]
    result = CliRunner().invoke(app, ["error-search", "--db", str(memory.database), "--project", "alpha",
                                     "--query", message, "--similar", "--limit", "1"])
    assert result.exit_code == 0 and "100% overlap" in result.output and "Check role" in result.output
    assert memory.related_errors("Connection refused") == []


def test_similarity_excludes_archived_and_unrelated_without_merging(tmp_path):
    memory = Dashboard(tmp_path, "alpha", tmp_path / "memory.db")
    first = memory.write("add", dict(title="Use SQLite", body="Store project memory locally."))
    second = memory.write("add", dict(title="Use sqlite", body="Store project memory locally offline."))
    memory.write("add", dict(title="Font", body="System font"))
    Dashboard(tmp_path, "beta", memory.database).write("add", dict(title="Use SQLite", body="Store project memory locally."))
    assert [row["id"] for row in memory.read(similar_id=int(first))] == [second]
    result = CliRunner().invoke(app, ["similar", "--id", first, "--db", str(memory.database), "--project", "alpha"])
    assert result.exit_code == 0 and "Use sqlite" in result.output
    memory.write("archive", {"id": second})
    assert memory.read(similar_id=int(first)) == []
    assert len(memory.read()["decisions"]) == 3


def test_recent_checkpoint_boosts_only_matching_decisions(tmp_path):
    with closing(sqlite3.connect(tmp_path / "memory.db")) as connection, connection:
        initialize_storage(connection)
        project = register_git_project(connection, GitProject("repo", "dev", "inode"))
        ids = [add_decision(connection, project_id=project, title=title, body="Shared text")
               for title in ("One", "Two", "Three", "Four", "Five")]
        def first_match():
            return search_decisions(connection, project_id=project, query="Shared", limit=1)[0]["id"]

        assert first_match() == ids[0]
        for index in range(21):
            save_checkpoint(
                connection, project_id=project, session_id=None, git_commit=None, request_key=str(index),
                payload=dict(objective="Test", completed=[], remaining=[], blockers=[],
                             decision_ids=[ids[1], ids[4]] if index == 0 else []),
            )
            if index == 0:
                assert first_match() == ids[1]
                assert search_decisions(connection, project_id=project, query="One")[0]["id"] == ids[0]
        assert first_match() == ids[0]
