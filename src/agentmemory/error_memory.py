"""Project-scoped, explicitly recorded error and remedy pairs."""

import re
import sqlite3
import unicodedata

from .secret_filter import reject_secrets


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


def save_error(connection: sqlite3.Connection, project: str, error: str, solution: str) -> int:
    if not isinstance(error, str) or not isinstance(solution, str):
        raise ValueError("Provide error and solution text.")
    error, solution = error.strip(), solution.strip()
    if not 0 < len(error) <= 1024 or not 0 < len(solution) <= 4096:
        raise ValueError("Provide an error (1–1024 characters) and a solution (1–4096 characters).")
    reject_secrets(project, error, solution)
    initialize_errors(connection)
    values = (project, error, solution)
    connection.execute(
        "INSERT INTO error_memory(project_id, error, solution) VALUES (?, ?, ?) "
        "ON CONFLICT(project_id, error, solution) DO NOTHING", values
    )
    return connection.execute(
        "SELECT id FROM error_memory WHERE project_id = ? AND error = ? AND solution = ?", values
    ).fetchone()[0]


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
