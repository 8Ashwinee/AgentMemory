import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

import pytest
from mcp import Client, StdioServerParameters

from agentmemory.dashboard import backups, schedule
from agentmemory.dashboard.backups import restore_snapshot, storage_info
from agentmemory.dashboard.data import Dashboard
from agentmemory.dashboard.server import LocalServer
from agentmemory.project import resolve_git_project


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setattr(backups, "default_database_path", lambda: tmp_path / "local.db")
    return Dashboard(tmp_path, "alpha", tmp_path / "shared.db")


def test_schedule_http_boundary_and_damaged_policy(memory):
    memory.write("add", dict(title="Example", body="Local"))
    with LocalServer(memory, 0) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def post(route, fields, headers):
            with closing(HTTPConnection(server.host, timeout=5)) as client:
                client.request("POST", "/api/backups" + route, json.dumps(fields), headers)
                response = client.getresponse()
                return response.status, json.loads(response.read())

        try:
            headers = {"Content-Type": "application/json", "X-AgentMemory": server.token}
            assert post("/schedule", {"hours": 24}, headers)[0] == 403
            headers["Origin"] = "http://" + server.host
            assert post("/schedule", {"hours": True}, headers)[0] == 400
            code, info = post("/schedule", {"hours": 24}, headers)
            assert code == 200 and info["schedule"]["state"] == "saved"
            identifier = info["backups"][0]["id"]
            (Path(info["directory"]) / "schedule.db").write_bytes(b"broken")
            code, info = post("", {}, headers)
            assert code == 200 and info["schedule"] is None and len(info["backups"]) == 2
            assert post("/restore", {"id": identifier}, headers)[0] == 200
        finally:
            server.shutdown()
            worker.join()


def test_schedule_scope_recovery_and_concurrent_checks(memory, monkeypatch):
    now = 1700000000
    monkeypatch.setattr(schedule, "time", lambda: now)
    other = Dashboard(memory.directory, "beta", memory.database)
    other.write("add", dict(title="Private", body="Other project"))
    memory.write("add", dict(title="First", body="Local"))
    memory.write("error", dict(error="Busy", solution="Wait"))
    assert not schedule.run_due(memory)
    assert not backups._directory(memory).exists()
    for value in (True, -1, "24", 2, None):
        with pytest.raises(ValueError):
            schedule.configure(memory, value)
    schedule.configure(memory, 24)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(schedule.run_due, [memory, memory])) == [False, True]
    assert schedule.status(other)["hours"] == 0
    assert schedule.status(memory)["due"] == now + 86400
    snapshot = storage_info(memory)["backups"][0]
    assert snapshot["id"].startswith("auto-")
    memory.write("add", dict(title="Later", body="Updated"))
    restored = Path(restore_snapshot(memory, snapshot["id"])["path"])
    recovered = Dashboard(memory.directory, "alpha", restored).read()
    assert [item["title"] for item in recovered["decisions"]] == ["First"]
    assert recovered["errors"][0]["solution"] == "Wait"
    assert Dashboard(memory.directory, "beta", restored).read()["decisions"] == []
    assert len(memory.read()["decisions"]) == 2
    now += 86399
    assert not schedule.run_due(memory)
    now += 1
    assert schedule.run_due(memory)
    schedule.configure(memory, 0)
    now += 864000
    assert not schedule.run_due(memory)
    assert len(storage_info(memory)["backups"]) == 2


def test_empty_retry_and_rotation_preserve_manual_and_restored_files(memory, monkeypatch):
    now = 1700000000
    monkeypatch.setattr(schedule, "time", lambda: now)
    schedule.configure(memory, 1)
    assert not schedule.run_due(memory)
    assert not memory.database.exists()
    assert schedule.status(memory)["state"] == "empty"
    memory.write("add", dict(title="Keep", body="Safe"))
    manual = storage_info(memory, create=True)["backups"][0]["id"]
    restored = Path(restore_snapshot(memory, manual)["path"])
    now += schedule.RETRY_SECONDS
    for _ in range(schedule.KEEP):
        assert schedule.run_due(memory)
        now += 3600
    before = storage_info(memory)["backups"]
    assert len(before) == schedule.KEEP + 1
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError("Full disk")
        patch.setattr(backups, "copy_project", fail)
        assert not schedule.run_due(memory)
        assert schedule.status(memory)["state"] == "failed"
        assert storage_info(memory)["backups"] == before
    assert not schedule.run_due(memory)
    now += schedule.RETRY_SECONDS
    assert schedule.run_due(memory)
    after = storage_info(memory)["backups"]
    assert len(after) == schedule.KEEP + 1 and after != before
    assert manual in {item["id"] for item in after}
    assert restored.is_file()
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


@pytest.mark.skipif(not shutil.which("git"), reason="Git required")
def test_stdio_startup_recovers_overdue_schedule(tmp_path, monkeypatch):
    for name in ("LOCALAPPDATA", "XDG_DATA_HOME", "HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    memory = Dashboard(tmp_path, resolve_git_project(tmp_path), tmp_path / "shared.db")
    memory.write("add", dict(title="Original", body="Local"))
    schedule.configure(memory, 168)

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-m", "agentmemory.mcp_server", "--worktree", str(tmp_path), "--db", str(memory.database)],
            env={key: str(tmp_path) for key in ("LOCALAPPDATA", "XDG_DATA_HOME", "HOME")},
        )
        async with Client(params, read_timeout_seconds=15) as client:
            await client.list_tools()
            # Allow for slow filesystem operations on hosted runners. A failed
            # snapshot waits five minutes before retrying, so fail immediately.
            loop = asyncio.get_running_loop()
            deadline = loop.time() + 30
            while True:
                policy = schedule.status(memory)
                if policy["state"] == "saved" and policy["last"]:
                    return
                if policy["state"] != "ready" or loop.time() >= deadline:
                    pytest.fail(f"MCP did not save the due backup: {policy}")
                await asyncio.sleep(0.25)

    asyncio.run(exercise())
    snapshots = storage_info(memory)["backups"]
    assert len(snapshots) == 1
    restored = Path(restore_snapshot(memory, snapshots[0]["id"])["path"])
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT title, body FROM decisions").fetchall() == [("Original", "Local")]
