"""Local backup policy shared by dashboard and stdio processes for one project."""

import logging
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Event, Thread
from time import time
from uuid import uuid4

from ..database.backup import DatabaseCopyError
from ..project import ProjectResolutionError
from .backups import SNAPSHOT_ID, _directory, project_snapshot
from .data import Dashboard

KEEP = 7
RETRY_SECONDS = 300
FAILURES = (OSError, sqlite3.Error, DatabaseCopyError, ProjectResolutionError)


def _path(memory: Dashboard) -> Path:
    return _directory(memory) / "schedule.db"


def status(memory: Dashboard) -> dict:
    path = _path(memory)
    if path.is_file():
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
            row = db.execute("SELECT hours, due, last_success, state FROM policy WHERE id = 1").fetchone()
            if row:
                return dict(hours=row[0], due=row[1], last=row[2], state=row[3], keep=KEEP)
    return dict(hours=0, due=None, last=None, state="off", keep=KEEP)


def configure(memory: Dashboard, hours: int) -> None:
    if type(hours) is not int or hours not in (0, 1, 24, 168):
        raise ValueError("Invalid backup interval.")
    memory.check_binding()
    path = _path(memory)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS policy (
            id INTEGER PRIMARY KEY CHECK(id = 1), hours INTEGER NOT NULL,
            due INTEGER, last_success INTEGER, state TEXT NOT NULL
        )""")
        db.execute("CREATE TABLE IF NOT EXISTS managed (name TEXT UNIQUE NOT NULL)")
        db.execute("""
            INSERT INTO policy VALUES (1, ?, ?, NULL, ?)
            ON CONFLICT(id) DO UPDATE SET hours = excluded.hours, state = excluded.state,
                due = CASE WHEN excluded.hours = 0 THEN NULL
                           ELSE coalesce(last_success + excluded.hours * 3600, 0) END
            WHERE hours != excluded.hours
        """, (hours, 0 if hours else None, "ready" if hours else "off"))


def _rotate(db: sqlite3.Connection, directory: Path) -> None:
    # Only expire snapshots published by this scheduler. Never glob user files.
    expired = db.execute("SELECT name FROM managed ORDER BY rowid DESC LIMIT -1 OFFSET ?", (KEEP,))
    for (name,) in expired.fetchall():
        if not name.startswith("auto-") or not SNAPSHOT_ID.fullmatch(name):
            raise DatabaseCopyError("Invalid automatic backup name.")
        path = directory / f"{name}.sqlite3"
        if path.is_symlink():
            continue
        path.unlink(missing_ok=True)
        db.execute("DELETE FROM managed WHERE name = ?", (name,))


def run_due(memory: Dashboard) -> bool:
    """Use the policy database as a cross-process lock, leaving the live store read-only."""
    path = _path(memory)
    if not path.is_file():
        return False
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        now = int(time())
        row = db.execute("SELECT hours FROM policy WHERE id = 1 AND hours > 0 AND due <= ?", (now,)).fetchone()
        if not row:
            return False
        name = "auto-" + uuid4().hex
        try:
            usage = project_snapshot(memory, name)
        except FAILURES:
            db.execute("UPDATE policy SET state = 'failed', due = ?", (now + RETRY_SECONDS,))
            return False
        if not any(item["count"] for item in usage.values()):
            db.execute("UPDATE policy SET state = 'empty', due = ?", (now + RETRY_SECONDS,))
            return False
        finished = int(time())
        db.execute("INSERT INTO managed VALUES (?)", (name,))
        db.execute("UPDATE policy SET last_success = ?, due = ?, state = 'saved'",
                   (finished, finished + row[0] * 3600))
        try:
            _rotate(db, path.parent)
        except (OSError, DatabaseCopyError):
            db.execute("UPDATE policy SET state = 'rotation_failed'")
        return True


@contextmanager
def backup_worker(memory: Dashboard):
    stop = Event()

    def poll():
        retry_delay = 1
        while not stop.is_set():
            try:
                run_due(memory)
            except FAILURES as error:
                # A transient policy lock can outlast a short MCP session.
                # Snapshot failures still use the persisted five-minute delay.
                logging.getLogger(__name__).warning(
                    "Backup policy check failed (%s). Retrying in %ds.", type(error).__name__, retry_delay,
                )
                stop.wait(retry_delay)
                retry_delay = min(60, retry_delay * 2)
            else:
                retry_delay = 1
                stop.wait(60)

    worker = Thread(target=poll, name="agentmemory-backup", daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()
