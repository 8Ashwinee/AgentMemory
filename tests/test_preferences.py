import json
import sqlite3
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread

import pytest
from typer.testing import CliRunner

from agentmemory import preferences, usage
from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.dashboard.server import LocalServer
from agentmemory.preferences import Preferences, save_preferences, scope_key
from agentmemory.project import GitProject


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "settings_path", lambda: tmp_path / "settings.db")
    monkeypatch.setattr(usage, "usage_path", lambda: tmp_path / "usage.db")
    monkeypatch.delenv("AGENTMEMORY_USAGE", raising=False)
    return Dashboard(tmp_path, "alpha", tmp_path / "memory.db")


def test_settings_http_boundary_and_scope(memory):
    with LocalServer(memory, 0) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def request(fields=None, **headers):
            with closing(HTTPConnection(server.host, timeout=5)) as client:
                if fields is None:
                    client.request("GET", "/api/settings", headers=headers)
                else:
                    client.request("POST", "/api/settings", json.dumps(fields), headers)
                response = client.getresponse()
                return response.status, json.loads(response.read())

        try:
            headers = {"X-AgentMemory": server.token, "Content-Type": "application/json"}
            assert request()[0] == 403
            defaults = request(**headers)[1]["settings"]
            assert defaults == Preferences().model_dump()
            assert not preferences.settings_path().exists()
            assert request(defaults, **headers)[0] == 403
            headers["Origin"] = "http://" + server.host
            for bad in [dict(archive_days=True), dict(archive_days=0), dict(sort="bad"), dict(usage=1),
                        dict(project="beta"), dict(auto_archive="true"), dict(match="unknown")]:
                assert request({**defaults, **bad}, **headers)[0] == 400
            assert request({}, **headers)[0] == 400
            changed = dict(defaults, archive_days=30, match="all", sort="title", usage=False)
            code, saved = request(changed, **headers)
            assert code == 200 and saved == dict(changed, revision=1)
            assert request(defaults, **headers)[0] == 409
            assert request(**headers)[1]["settings"] == saved
            assert not memory.database.exists()
            assert Dashboard(memory.directory, "beta", memory.database).settings() == Preferences()
            assert Dashboard(memory.directory, "alpha", memory.directory / "other.db").settings() == Preferences()
        finally:
            server.shutdown()
            worker.join()


def test_startup_policy_and_cli_override(memory, monkeypatch):
    monkeypatch.setattr(LocalServer, "serve_forever", lambda self: None)
    memory.write("add", dict(title="Review", body="Local"))
    with closing(sqlite3.connect(memory.database)) as db, db:
        db.execute("UPDATE decision_activity SET touched_at=unixepoch()-45*86400")
    assert memory.read()["decisions"][0]["archiveAge"] is None
    scope = scope_key(memory.database, memory.scope)
    saved = save_preferences(scope, Preferences(archive_days=30).model_dump())
    assert memory.read()["decisions"][0]["archiveAge"] == 45
    args = ["dashboard", "--db", str(memory.database), "--project", "alpha", "--no-open"]
    runner = CliRunner()
    assert runner.invoke(app, args).exit_code == 0
    assert not memory.read()["decisions"][0]["archived"]
    save_preferences(scope, dict(saved.model_dump(), auto_archive=True))
    assert runner.invoke(app, args + ["--auto-archive-days", "60"]).exit_code == 0
    assert not memory.read()["decisions"][0]["archived"]
    assert runner.invoke(app, args).exit_code == 0
    assert memory.read()["decisions"][0]["archived"]


def test_live_usage_opt_out_and_environment_override(memory, monkeypatch):
    project = GitProject("repo/.git", "device", "inode")
    scope = scope_key(memory.database, project)
    usage.record_call(scope, "memory_get", 100, None)
    saved = save_preferences(scope, Preferences(usage=False).model_dump())
    usage.record_call(scope, "memory_get", 200, None)
    assert usage.usage_report(memory.database, project)["rows"][0]["sent_bytes"] == 100
    save_preferences(scope, dict(saved.model_dump(), usage=True))
    usage.record_call(scope, "memory_get", 300, None)
    monkeypatch.setenv("AGENTMEMORY_USAGE", "0")
    usage.record_call(scope, "memory_get", 400, None)
    assert usage.usage_report(memory.database, project)["rows"][0]["sent_bytes"] == 400


def test_damaged_preferences_skip_usage_and_auto_archive(memory, monkeypatch):
    monkeypatch.setattr(LocalServer, "serve_forever", lambda self: None)
    memory.write("add", dict(title="Safe", body="Keep"))
    preferences.settings_path().write_bytes(b"corrupt")
    usage.record_call(scope_key(memory.database, memory.scope), "memory_get", 100, None)
    assert not usage.usage_path().exists()
    run = CliRunner().invoke(app, ["dashboard", "--db", str(memory.database), "--project", "alpha", "--no-open"])
    assert run.exit_code == 0 and "skipped" in run.output
    assert not memory.read()["decisions"][0]["archived"]
