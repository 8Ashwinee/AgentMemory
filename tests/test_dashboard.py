import json
import sqlite3
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread

import pytest

from agentmemory.checkpoints import save_checkpoint
from agentmemory.dashboard.data import Dashboard
from agentmemory.dashboard.server import LocalServer
from agentmemory.database.store import register_git_project
from agentmemory.project import GitProject, ProjectResolutionError
from agentmemory.storage import (
    RevisionConflictError, add_decision, initialize_storage, search_decisions, update_decision,
)


@pytest.fixture
def memory(tmp_path):
    return Dashboard(tmp_path, "alpha", tmp_path / "memory.sqlite3")


def test_empty_read_and_project_bound_lifecycle(memory):
    assert memory.read()["decisions"] == []
    assert not memory.database.exists()
    fields = {"title": "SQLite", "body": "Keep it local."}
    first = memory.write("add", fields)
    assert memory.write("add", fields) == first
    with closing(sqlite3.connect(memory.database)) as connection, connection:
        update_decision(connection, project_id="alpha", decision_id=int(first), title="FTS", body="Local search")
        other = add_decision(connection, project_id="beta", title="Private", body="Other project")
    assert memory.read(int(first))[0]["title"] == "SQLite"
    assert memory.read(other) == []
    with pytest.raises(LookupError):
        memory.write("archive", {"id": other})
    memory.write("archive", {"id": first})
    assert memory.read()["decisions"][0]["archived"]
    memory.write("restore", {"id": first})
    assert [item["title"] for item in memory.read()["decisions"]] == ["FTS"]


def test_edits_preserve_each_version_and_reject_stale_or_inaccessible_records(memory):
    original = {"title": "Original", "body": "First rationale"}
    decision = memory.write("add", original)
    changes = dict(id=decision, revision=1, title="Revised", body="Second rationale")
    assert memory.read()["decisions"][0]["revision"] == 1
    memory.write("update", changes)
    with pytest.raises(RevisionConflictError):
        memory.write("update", {**changes, "body": "Stale"})
    with pytest.raises(LookupError):
        Dashboard(memory.directory, "beta", memory.database).write("update", changes)
    memory.write("update", dict(id=decision, revision=2, title="Latest", body="Final rationale"))
    current = memory.read()["decisions"][0]
    assert (current["revision"], current["title"], current["body"]) == (3, "Latest", "Final rationale")
    with closing(sqlite3.connect(memory.database)) as connection:
        assert not search_decisions(connection, project_id="alpha", query="Original")
        assert search_decisions(connection, project_id="alpha", query="Latest")[0]["id"] == int(decision)
    memory.write("archive", {"id": decision})
    with pytest.raises(LookupError):
        memory.write("update", {**changes, "revision": 3})
    assert memory.read(int(decision)) == [
        {"revision_number": 1, **original},
        {"revision_number": 2, "title": "Revised", "body": "Second rationale"},
    ]


def test_git_binding_sessions_and_conflicts(memory, monkeypatch):
    project = GitProject("project/.git", "device", "inode")
    monkeypatch.setattr("agentmemory.dashboard.data.resolve_git_project", lambda path: project)
    dashboard = Dashboard(memory.directory, project, memory.database)
    with closing(sqlite3.connect(memory.database)) as connection, connection:
        initialize_storage(connection)
        project_id = register_git_project(connection, project)
        for value in ("sqlite", "postgres"):
            add_decision(connection, project_id=project_id, title=value, body="Engine",
                         decision_key="database", decision_value=value)
        session = None
        for step in ("start", "finish"):
            checkpoint = save_checkpoint(
                connection, project_id=project_id, session_id=session, git_commit=None,
                request_key=step, payload=dict(objective=step, completed=[], remaining=[],
                                               blockers=[], decision_ids=[]),
            )
            session = checkpoint.session_id
    data = dashboard.read()
    assert [item["conflict"] for item in data["decisions"]] == [True, True]
    assert len(data["sessions"]) == 1
    assert data["sessions"][0]["checkpoints"][0]["notes"]["objective"] == "finish"
    dashboard.write("archive", {"id": data["decisions"][0]["id"]})
    assert not any(item["conflict"] for item in dashboard.read()["decisions"])
    project = GitProject("new/.git", "other", "inode")
    with pytest.raises(ProjectResolutionError):
        dashboard.read()
    with pytest.raises(ProjectResolutionError):
        dashboard.write("add", {"title": "Test", "body": "Changed project"})


def test_local_http_boundary_and_secret_rejection(memory):
    with LocalServer(memory, 0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def request(path, body=None, **headers):
            with closing(HTTPConnection(server.host, timeout=5)) as client:
                client.request("POST" if body else "GET", path, body, headers)
                response = client.getresponse()
                return response.status, response.read()

        try:
            assert server.server_address[0] == "127.0.0.1"
            assert request("/")[0] == 200
            assert request("/api/memory")[0] == 403
            assert request("/api/export/jsonl")[0] == 403
            assert request("/api/usage")[0] == 403
            headers = {"X-AgentMemory": server.token, "Content-Type": "application/json"}
            assert request("/api/memory", Host="example.org", **headers)[0] == 403
            assert request("/api/memory", **headers)[0] == 200
            status, usage = request("/api/usage", **headers)
            assert status == 200 and json.loads(usage)["rows"] == []
            assert request("/../storage.py", **headers)[0] == 404
            body = json.dumps({"title": "Test", "body": "api_key=synthetic-test-value-42"})
            assert request("/api/add", body, Origin="http://other.test", **headers)[0] == 403
            headers["Origin"] = "http://" + server.host
            status, message = request("/api/add", body, **headers)
            assert status == 400 and b"synthetic" not in message
            assert memory.read()["decisions"] == []
            safe = json.dumps({"title": "Local", "body": "Save me", "project": "beta"})
            assert request("/api/add", safe, **headers)[0] == 200
            assert memory.read()["decisions"][0]["title"] == "Local"
            update = {"id": "1", "title": "Edited", "body": "New text"}
            assert request("/api/update", json.dumps(update), **headers)[0] == 400
            update["revision"] = 1
            secret = json.dumps({**update, "body": "api_key=synthetic-test-value-42"})
            assert request("/api/update", secret, **headers)[0] == 400
            assert request("/api/update", json.dumps(update), **headers)[0] == 200
            assert request("/api/update", json.dumps(update), **headers)[0] == 409
            status, history = request("/api/history/1", **headers)
            assert status == 200
            assert json.loads(history) == [{"revision_number": 1, "title": "Local", "body": "Save me"}]
            status, exported = request("/api/export/jsonl", **headers)
            assert status == 200
            assert json.loads(json.loads(exported)["content"]) == {"id": 1, "title": "Edited", "body": "New text"}
            assert request("/api/export/plugin", **headers)[0] == 400
            memory.write("error", {"error": "SQLite busy, line 42", "solution": "Close the writer"})
            query = json.dumps({"query": "SQLite busy, line 16"})
            status, matches = request("/api/related-errors", query, **headers)
            assert status == 200 and json.loads(matches)[0]["score"] == 100
            snapshot = dict(id=1, originalError="SQLite busy, line 42", originalSolution="Close the writer")
            edit = json.dumps(dict(**snapshot, error="Busy", solution="Wait"))
            assert request("/api/error-update", edit, **headers)[0] == 200
            assert request("/api/error-update", edit, **headers)[0] == 409
            delete = json.dumps(dict(**snapshot, confirm=True))
            assert request("/api/error-delete", delete, **headers)[0] == 409
            current = dict(id=1, originalError="Busy", originalSolution="Wait")
            assert request("/api/error-delete", json.dumps(current), **headers)[0] == 400
            delete = json.dumps(dict(**current, confirm=True))
            assert request("/api/error-delete", delete, **headers)[0] == 200
            assert memory.read()["errors"] == []
        finally:
            server.shutdown()
            thread.join()
