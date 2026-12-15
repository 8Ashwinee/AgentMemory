import hashlib
import os
import re
import sqlite3
from pathlib import Path
from uuid import uuid4

from .._mcp.database import _read_database
from ..database.backup import DatabaseCopyError, copy_database
from ..database.project_backup import copy_project
from ..database.store import find_git_project_id
from ..project import GitProject, default_database_path
from .data import Dashboard


def _directory(memory: Dashboard) -> Path:
    identity = repr((os.path.normcase(str(memory.database.resolve())), memory.scope))
    key = hashlib.sha256(identity.encode()).hexdigest()
    return default_database_path().parent / "backups" / key


def _usage(connection: sqlite3.Connection, project: str) -> dict:
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    usage = {}
    for table, fields in (
        ("decisions", ("title", "body")),
        ("decision_revisions", ("title", "body")),
        ("session_checkpoints", ("payload",)),
        ("error_memory", ("error", "solution")),
        ("decision_embeddings", ("vector",)),
    ):
        count, size = 0, 0
        if table in tables:
            lengths = " + ".join(f"length(CAST({field} AS BLOB))" for field in fields)
            count, size = connection.execute(
                f"SELECT count(*), coalesce(sum({lengths}), 0) FROM {table} WHERE project_id = ?",
                (project,),
            ).fetchone()
        usage[table] = {"count": count, "bytes": size}
    return usage


def _snapshots(directory: Path) -> list[dict]:
    snapshots = []
    for path in directory.glob("*.sqlite3"):
        if not re.fullmatch(r"[0-9a-f]{32}", path.stem) or path.is_symlink() or not path.is_file():
            continue
        info = path.stat()
        snapshots.append(dict(id=path.stem, created=info.st_mtime, bytes=info.st_size))
    return sorted(snapshots, key=lambda item: item["created"], reverse=True)


def storage_info(memory: Dashboard, *, create: bool = False) -> dict:
    memory.check_binding()
    directory = _directory(memory)
    usage = {}
    with _read_database(memory.database) as connection:
        if connection is not None:
            project = memory.scope
            if isinstance(project, GitProject):
                project = find_git_project_id(connection, project)
            if project is not None:
                usage = _usage(connection, project)
            if create and any(item["count"] for item in usage.values()):
                directory.mkdir(parents=True, mode=0o700, exist_ok=True)
                copy_project(connection, project, directory / f"{uuid4().hex}.sqlite3")
            elif create:
                raise DatabaseCopyError("There are no project records to back up.")
        elif create:
            raise DatabaseCopyError("There are no project records to back up.")
    return dict(usage=usage, backups=_snapshots(directory), directory=str(directory))


def restore_snapshot(memory: Dashboard, identifier: str) -> dict:
    memory.check_binding()
    if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise ValueError
    directory = _directory(memory)
    source = directory / f"{identifier}.sqlite3"
    if source.is_symlink() or not source.is_file():
        raise DatabaseCopyError("Backup unavailable. Refresh the backup list.")
    destination = directory / f"restored-{uuid4().hex}.sqlite3"
    copy_database(source, destination)
    return {"path": str(destination)}
