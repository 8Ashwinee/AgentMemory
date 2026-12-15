"""Project-scoped, explicitly recorded error and remedy pairs."""

import re
import sqlite3
import unicodedata

from .secret_filter import reject_secrets


class ErrorConflict(ValueError):
    """An edit would overwrite another change or duplicate an existing pair."""


def initialize_errors(connection: sqlite3.Connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS error_memory (
            id INTEGER PRIMARY KEY,
            project_id TEXT NOT NULL,
            error TEXT NOT NULL,
            solution TEXT NOT NULL,
            UNIQUE(project_id, error, solution)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS error_id_floor (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            last_deleted_id INTEGER NOT NULL
        )
    """)


def _validate(project: str, error: str, solution: str) -> tuple[str, str]:
    if not isinstance(error, str) or not isinstance(solution, str):
        raise ValueError("Provide error and solution text.")
    error, solution = error.strip(), solution.strip()
    if not 0 < len(error) <= 1024 or not 0 < len(solution) <= 4096:
        raise ValueError("Provide an error (1–1024 characters) and a solution (1–4096 characters).")
    reject_secrets(project, error, solution)
    return error, solution


def save_error(connection: sqlite3.Connection, project: str, error: str, solution: str) -> int:
    error, solution = _validate(project, error, solution)
    initialize_errors(connection)
    values = (project, error, solution)
    connection.execute(
        """
        INSERT INTO error_memory(id, project_id, error, solution)
        VALUES (MAX(COALESCE((SELECT MAX(id) FROM error_memory), 0),
                    COALESCE((SELECT last_deleted_id FROM error_id_floor), 0)) + 1, ?, ?, ?)
        ON CONFLICT(project_id, error, solution) DO NOTHING
        """, values
    )
    return connection.execute(
        "SELECT id FROM error_memory WHERE project_id = ? AND error = ? AND solution = ?", values
    ).fetchone()[0]


def _current(connection, project, record_id, expected):
    if type(record_id) is not int or not 1 <= record_id < 2**63:
        raise ValueError("Invalid error ID.")
    if not connection.in_transaction:
        connection.execute("BEGIN IMMEDIATE")
    initialize_errors(connection)
    row = connection.execute(
        "SELECT error, solution FROM error_memory WHERE project_id = ? AND id = ?", (project, record_id)
    ).fetchone()
    if row is None:
        raise LookupError("Error not found.")
    if expected is not None and tuple(row) != expected:
        raise ErrorConflict("This error changed. Refresh and review it before trying again.")
    return row


def update_error(
    connection: sqlite3.Connection, project: str, record_id: int, *,
    error: str | None = None, solution: str | None = None, expected: tuple[str, str] | None = None,
) -> None:
    if error is None and solution is None:
        raise ValueError("Provide an error message or solution.")
    message, remedy = _current(connection, project, record_id, expected)
    values = _validate(project, message if error is None else error, remedy if solution is None else solution)
    try:
        connection.execute(
            "UPDATE error_memory SET error = ?, solution = ? WHERE project_id = ? AND id = ?",
            (*values, project, record_id),
        )
    except sqlite3.IntegrityError as exc:
        if exc.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise
        raise ErrorConflict("This error and solution already exist.") from exc


def delete_error(
    connection: sqlite3.Connection, project: str, record_id: int, *,
    expected: tuple[str, str] | None = None,
) -> None:
    _current(connection, project, record_id, expected)
    connection.execute("""
        INSERT INTO error_id_floor VALUES (1, ?)
        ON CONFLICT(singleton) DO UPDATE SET last_deleted_id = MAX(last_deleted_id, excluded.last_deleted_id)
    """, (record_id,))
    connection.execute("DELETE FROM error_memory WHERE project_id = ? AND id = ?", (project, record_id))


def _signature(message: str) -> tuple[set[str], set[str]]:
    text = unicodedata.normalize("NFKC", message).casefold()
    text = re.sub(r"\b(?:line|pid|port|thread)\s*[:=#]?\s*\d+\b|\b0x[a-f0-9]{6,}\b", " ", text)
    words = set(re.findall(r"\w+", text))
    codes = {word for word in words if any(char.isdigit() for char in word)}
    return words, codes


def search_errors(
    connection: sqlite3.Connection, project: str, query: str = "", *,
    limit: int | None = None, similar: bool = False, exclude_id: int | None = None,
):
    maximum = 1024 if similar else 512
    if len(query) > maximum:
        raise ValueError(f"Use at most {maximum} search characters.")
    if not connection.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='error_memory'").fetchone():
        return []
    terms = query.casefold().split()
    if similar:
        target, codes = _signature(query)
        if not target:
            return []
    results = []
    rows = connection.execute(
        "SELECT id, error, solution FROM error_memory WHERE project_id = ? ORDER BY id DESC", (project,)
    )
    for record_id, error, solution in rows:
        if record_id == exclude_id:
            continue
        if similar:
            words, other_codes = _signature(error)
            common = len(target & words)
            if codes != other_codes or (common < 2 and target != words):
                continue
            score = 2 * common / (len(target) + len(words))
            if score >= 0.7:
                results.append(dict(id=record_id, error=error, solution=solution, score=round(100 * score)))
        else:
            text = (error + " " + solution).casefold()
            if all(term in text for term in terms):
                results.append(dict(id=record_id, error=error, solution=solution))
                if len(results) == limit:
                    break
    if similar:
        results.sort(key=lambda item: -item["score"])
    return results[:limit] if limit else results
