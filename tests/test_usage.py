import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from agentmemory import usage
from agentmemory.project import GitProject


@pytest.fixture
def counters(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTMEMORY_USAGE", raising=False)
    monkeypatch.setattr(usage, "usage_path", lambda: tmp_path / "reports" / "usage.sqlite3")
    return tmp_path / "memory.sqlite3", GitProject("private-worktree/.git", "device", "inode")


def test_usage_is_scoped_and_contains_only_daily_aggregates(counters):
    database, project = counters
    scope = usage.scope_key(database, project)
    assert usage.usage_report(database, project)["rows"] == []
    assert not usage.usage_path().exists()
    usage.record_call(scope, "memory_search", 120, 320)
    usage.record_call(scope, "memory_search", 60, 60)
    usage.record_call(scope, "untrusted-name", 80, 90)
    report = usage.usage_report(database, project)
    assert report["rows"] == [
        dict(day=report["today"], tool="memory_search", calls=2, reduced=1, before_bytes=380, sent_bytes=180)
    ]
    assert not database.exists()
    assert b"private-worktree" not in usage.usage_path().read_bytes()
    assert not usage.usage_report(database, GitProject("other", "device", "inode"))["rows"]
    assert not usage.usage_report(database.with_name("other.db"), project)["rows"]
    assert not usage.usage_report(database, "named")["git"]


def test_usage_retention_and_concurrent_updates(counters):
    database, project = counters
    scope = usage.scope_key(database, project)
    usage.record_call(scope, "memory_get", 40, None)
    today = datetime.now(UTC).date()
    with closing(sqlite3.connect(usage.usage_path())) as db, db:
        for age in (89, 90):
            db.execute("INSERT INTO daily_usage VALUES (?, ?, 'memory_get', 1, 0, 40, 40)",
                       (scope, (today - timedelta(days=age)).isoformat()))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda size: usage.record_call(scope, "memory_get", size, None), range(1, 7)))
    current, oldest = usage.usage_report(database, project)["rows"]
    assert current["calls"] == 7 and current["sent_bytes"] == current["before_bytes"] == 61
    assert oldest["day"] == (today - timedelta(days=89)).isoformat()
    with closing(sqlite3.connect(usage.usage_path())) as db:
        assert db.execute("SELECT count(*) FROM daily_usage").fetchone()[0] == 2


def test_disabled_or_unavailable_reports_do_not_block_memory(counters, monkeypatch):
    scope = usage.scope_key(*counters)
    monkeypatch.setenv("AGENTMEMORY_USAGE", "0")
    usage.record_call(scope, "memory_get", 40, None)
    assert not usage.usage_path().exists()
    monkeypatch.delenv("AGENTMEMORY_USAGE")
    usage.usage_path().parent.write_bytes(b"file instead of directory")
    usage.record_call(scope, "memory_get", 40, None)
    assert not usage.usage_path().exists()
