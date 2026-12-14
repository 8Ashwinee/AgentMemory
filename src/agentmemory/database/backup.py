import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


class DatabaseCopyError(Exception):
    """The database could not be copied or validated."""


def _check_backup_progress(status: int, remaining: int, total: int) -> None:
    # SQLite's connection timeout has already allowed a busy database to clear.
    if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        raise DatabaseCopyError("The source database is busy. Retry the command.")


def _validate_snapshot(connection: sqlite3.Connection) -> None:
    columns = {
        column[1] for column in connection.execute("PRAGMA table_info('decisions')")
    }
    if not {"id", "project_id", "title", "body"} <= columns:
        raise DatabaseCopyError("The source is not an AgentMemory database.")

    integrity = connection.execute("PRAGMA integrity_check").fetchall()
    invalid_reference = connection.execute("PRAGMA foreign_key_check").fetchone()
    if integrity != [("ok",)] or invalid_reference is not None:
        raise DatabaseCopyError("The database failed SQLite integrity checks.")


def copy_database(source: Path, destination: Path) -> None:
    """Copy the entire database to a validated, standalone new file."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(f"{destination}{suffix}"):
            raise DatabaseCopyError("The destination or one of its SQLite files already exists.")

    source_uri = f"{source.resolve(strict=True).as_uri()}?mode=ro"
    with TemporaryDirectory(dir=destination.parent, prefix=".agentmemory-") as staging:
        snapshot = Path(staging) / "snapshot.sqlite3"
        snapshot.touch(mode=0o600, exist_ok=False)
        with (
            closing(sqlite3.connect(source_uri, uri=True)) as original,
            closing(sqlite3.connect(snapshot)) as copy,
        ):
            original.backup(copy, progress=_check_backup_progress)
            if copy.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise DatabaseCopyError("SQLite could not create a standalone database file.")
            _validate_snapshot(copy)

        # Publish the completed file atomically and fail if the path was taken.
        os.link(snapshot, destination)
