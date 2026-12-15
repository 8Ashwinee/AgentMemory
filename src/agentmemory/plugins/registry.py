"""Project-scoped snapshots of explicitly imported TOML. No directory discovery."""

import sqlite3
from contextlib import closing

from ..project import default_database_path
from .loader import NAME, parse, template_renderer


def registry_path():
    return default_database_path().parent / "plugins.sqlite3"


def installed(scope: str) -> list[dict]:
    path = registry_path()
    if not path.exists():
        return []
    result = []
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute("SELECT name, data, enabled FROM plugins WHERE scope=? ORDER BY name", (scope,))
        for name, data, enabled in rows:
            try:
                spec = parse(data)
                if spec.get("name") != name:
                    raise ValueError
                result.append(dict(spec, enabled=bool(enabled)))
            except (TypeError, ValueError, AttributeError):
                result.append(dict(name=name, type="invalid", enabled=False, description="Invalid plugin data."))
    return result


def change(scope: str, action: str, name: str = "", data: bytes = b"") -> str:
    if action == "install":
        name = parse(data).get("name")
        if not name:
            raise ValueError("Install requires version 2. Use version 1 directly with export --plugin.")
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("Invalid plugin name.")
    path = registry_path()
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if not path.exists():
        path.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS plugins (
            scope TEXT NOT NULL, name TEXT NOT NULL, data BLOB NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(scope, name)
        )""")
        if action == "install":
            try:
                db.execute("INSERT INTO plugins(scope,name,data) VALUES (?,?,?)", (scope, name, data))
            except sqlite3.IntegrityError:
                raise ValueError("Plugin already installed. Remove it before replacing it.") from None
            return name
        row = db.execute("SELECT data FROM plugins WHERE scope=? AND name=?", (scope, name)).fetchone()
        if not row:
            raise ValueError("Plugin not found in this project.")
        if action == "remove":
            db.execute("DELETE FROM plugins WHERE scope=? AND name=?", (scope, name))
        elif action in ("enable", "disable"):
            if action == "enable" and parse(row[0]).get("name") != name:
                raise ValueError("Invalid plugin.")
            db.execute("UPDATE plugins SET enabled=? WHERE scope=? AND name=?", (action == "enable", scope, name))
        else:
            raise ValueError("Unknown plugin action.")
    return name


def export_renderer(scope, name):
    for spec in installed(scope):
        if spec["name"] == name and spec["enabled"]:
            return template_renderer(spec)
    raise ValueError("Enable the export plugin in this project first.")
