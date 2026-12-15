"""Per-project preferences kept outside the project memory and its backups."""

import hashlib
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .project import GitProject, default_database_path
from .retention import DEFAULT_DAYS


class Preferences(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)

    revision: int = Field(default=0, ge=0, lt=2**63 - 1)
    archive_days: int = Field(default=DEFAULT_DAYS, ge=1, le=36500)
    auto_archive: bool = False
    match: Literal["phrase", "all"] = "phrase"
    sort: Literal["priority", "new", "old", "title"] = "priority"
    include_query: bool = False
    usage: bool = True


class SettingsConflict(Exception):
    pass


def scope_key(database: Path, project: GitProject | str) -> str:
    identity = repr((os.path.normcase(str(database.resolve())), project))
    return hashlib.sha256(identity.encode()).hexdigest()


def settings_path() -> Path:
    return default_database_path().parent / "preferences.sqlite3"


def _read(db: sqlite3.Connection, scope: str) -> Preferences:
    row = db.execute("SELECT value FROM preferences WHERE scope = ?", (scope,)).fetchone()
    return Preferences.model_validate_json(row[0]) if row else Preferences()


def preferences(scope: str) -> Preferences:
    path = settings_path()
    if not path.exists():
        return Preferences()
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=0.2)) as db:
        return _read(db, scope)


def save_preferences(scope: str, fields: dict) -> Preferences:
    if not isinstance(fields, dict) or set(fields) != set(Preferences.model_fields):
        raise ValueError("Incomplete project settings.")
    requested = Preferences.model_validate(fields)
    path = settings_path()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS preferences (scope TEXT PRIMARY KEY, value TEXT NOT NULL)")
        if requested.revision != _read(db, scope).revision:
            raise SettingsConflict
        saved = requested.model_copy(update={"revision": requested.revision + 1})
        db.execute("INSERT INTO preferences VALUES (?, ?) ON CONFLICT(scope) DO UPDATE SET value=excluded.value",
                   (scope, saved.model_dump_json()))
        return saved
