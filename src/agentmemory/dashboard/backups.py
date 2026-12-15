import re
import sqlite3
from pathlib import Path
from uuid import uuid4

from .._mcp.database import _read_database
from ..database.backup import DatabaseCopyError, copy_database
from ..database.project_backup import copy_project
from ..database.store import find_git_project_id
from ..project import GitProject, default_database_path
from ..preferences import scope_key
from .data import Dashboard

SNAPSHOT_ID = re.compile(r"(?:auto-)?[0-9a-f]{32}")


def _directory(memory: Dashboard) -> Path:
    key = scope_key(memory.database, memory.scope)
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
        if not SNAPSHOT_ID.fullmatch(path.stem) or path.is_symlink() or not path.is_file():
            continue
        try:
            info = path.stat()
        except FileNotFoundError:
            continue  # A concurrent rotation removed this snapshot.
        snapshots.append(dict(id=path.stem, created=info.st_mtime, bytes=info.st_size))
    return sorted(snapshots, key=lambda item: item["created"], reverse=True)


def project_snapshot(memory: Dashboard, identifier: str | None = None) -> dict:
    if identifier is not None and not SNAPSHOT_ID.fullmatch(identifier):
        raise ValueError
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
            if identifier and any(item["count"] for item in usage.values()):
                directory.mkdir(parents=True, mode=0o700, exist_ok=True)
                copy_project(connection, project, directory / f"{identifier}.sqlite3")
    return usage


def storage_info(memory: Dashboard, *, create: bool = False) -> dict:
    usage = project_snapshot(memory, uuid4().hex if create else None)
    if create and not any(item["count"] for item in usage.values()):
        raise DatabaseCopyError("There are no project records to back up.")
    directory = _directory(memory)
    return dict(usage=usage, backups=_snapshots(directory), directory=str(directory))


def restore_snapshot(memory: Dashboard, identifier: str) -> dict:
    memory.check_binding()
    if not isinstance(identifier, str) or not SNAPSHOT_ID.fullmatch(identifier):
        raise ValueError
    directory = _directory(memory)
    source = directory / f"{identifier}.sqlite3"
    if source.is_symlink() or not source.is_file():
        raise DatabaseCopyError("Backup unavailable. Refresh the backup list.")
    destination = directory / f"restored-{uuid4().hex}.sqlite3"
    copy_database(source, destination)
    return {"path": str(destination)}
