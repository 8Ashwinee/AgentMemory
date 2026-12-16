"""Short SQLite transactions. Durable analysis batches are private until snapshot publication."""

import json
import sqlite3
from contextlib import closing, contextmanager
from hashlib import sha256
from time import time
from uuid import uuid4

from .._mcp.database import _write_database
from ..database.store import register_git_project
from .reader import ScanError

from . import snapshots

VERSION = 1


def digest(*parts):
    return sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def initialize(db):
    snapshots.initialize(db)
    db.execute("""CREATE TABLE IF NOT EXISTS git_scan (
        project TEXT, checkout TEXT, info TEXT NOT NULL, PRIMARY KEY(project, checkout))""")
    db.execute("""CREATE TABLE IF NOT EXISTS git_finding (
        project TEXT, checkout TEXT, key TEXT, item TEXT NOT NULL, PRIMARY KEY(project, checkout, key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS git_review (
        project TEXT, key TEXT, state TEXT NOT NULL, decision INTEGER, error INTEGER,
        PRIMARY KEY(project,key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS git_batch (
        project TEXT, key TEXT, value TEXT NOT NULL, PRIMARY KEY(project,key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS git_lease (
        project TEXT PRIMARY KEY, token TEXT, expires REAL)""")
    for table, field in (("decisions", "decision"), ("error_memory", "error")):
        if exists(db, table):
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS git_unlink_{field} AFTER DELETE ON {table}
                BEGIN DELETE FROM git_review WHERE project=OLD.project_id AND {field}=OLD.id; END""")


def exists(db, name="git_scan"):
    return (
        db is not None
        and db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (name,)).fetchone()
        is not None
    )


def previous(db, project, checkout):
    if not exists(db):
        return {}
    row = db.execute(
        "SELECT info FROM git_scan WHERE project=? AND checkout=?", (project, checkout)
    ).fetchone()
    return json.loads(row[0]) if row else {}


@contextmanager
def lease(memory):
    token = uuid4().hex
    with _write_database(memory.database, create_parent=memory.create_parent) as db:
        initialize(db)
        project = register_git_project(db, memory.scope)
        db.execute("DELETE FROM git_lease WHERE project=? AND expires<?", (project, time()))
        if not db.execute(
            "INSERT OR IGNORE INTO git_lease VALUES (?,?,?)", (project, token, time() + 75)
        ).rowcount:
            raise ScanError("Scan already running. After an interruption retry in 75 seconds.")
    with closing(sqlite3.connect(memory.database)) as db:
        try:
            yield db, project, token
        finally:
            with db:
                db.execute("DELETE FROM git_lease WHERE project=? AND token=?", (project, token))


def get(db, project, key):
    row = db.execute("SELECT value FROM git_batch WHERE project=? AND key=?", (project, key)).fetchone()
    return json.loads(row[0]) if row else None


def save(db, project, values, token):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            "SELECT 1 FROM git_lease WHERE project=? AND token=?", (project, token)
        ).fetchone():
            raise ScanError("Scan cancelled.")
        db.executemany(
            "INSERT OR REPLACE INTO git_batch VALUES (?,?,?)",
            ((project, key, json.dumps(value)) for key, value in values),
        )


def publish(db, project, token, checkout, summary, rows, validate, chains):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute(
            "SELECT 1 FROM git_lease WHERE project=? AND token=?", (project, token)
        ).fetchone():
            raise ScanError("Scan expired.")
        snapshots.rotate(db, project, checkout, previous(db, project, checkout), summary, chains)
        db.execute("DELETE FROM git_finding WHERE project=? AND checkout=?", (project, checkout))
        db.executemany(
            "INSERT INTO git_finding VALUES (?,?,?,?)",
            ((project, checkout, key, json.dumps(row)) for key, row in rows.items()),
        )
        db.execute(
            "INSERT OR REPLACE INTO git_scan VALUES (?,?,?)", (project, checkout, json.dumps(summary))
        )
        validate()
