"""Reversible cleanup based on explicit decision writes."""

import json
import sqlite3
from time import time


DEFAULT_DAYS = 90
DAY = 86400


def touch_decision(connection: sqlite3.Connection, project: str, decision_id: int) -> None:
    connection.execute(
        """
        INSERT INTO decision_activity(project_id, decision_id, touched_at)
        VALUES (?, ?, ?)
        ON CONFLICT(project_id, decision_id) DO UPDATE SET touched_at = excluded.touched_at
        """,
        (project, decision_id, int(time())),
    )


def candidates(connection: sqlite3.Connection, project: str, days: int) -> dict[int, int]:
    """Return eligible IDs and elapsed whole days, oldest first."""
    if not 1 <= days <= 36500:
        raise ValueError("Use a cleanup age between 1 and 36500 days.")
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    if "decision_activity" not in tables:
        return {}
    now = int(time())
    rows = connection.execute(
        """
        SELECT d.id, t.touched_at
        FROM decision_activity t
        JOIN decisions d ON d.project_id = t.project_id AND d.id = t.decision_id
        WHERE t.project_id = ? AND t.touched_at <= ?
          AND NOT EXISTS (
              SELECT 1 FROM decision_archives a WHERE a.project_id = t.project_id AND a.decision_id = d.id
          )
          AND NOT EXISTS (
              SELECT 1 FROM decision_positions p WHERE p.project_id = t.project_id AND p.decision_id = d.id
          )
          AND NOT EXISTS (
              SELECT 1 FROM decision_evidence e WHERE e.project_id = t.project_id AND e.decision_id = d.id
          )
        ORDER BY t.touched_at, d.id
        """,
        (project, now - days * DAY),
    )
    eligible = {record: (now - touched) // DAY for record, touched in rows}
    if eligible and "session_checkpoints" in tables:
        for (payload,) in connection.execute(
            "SELECT payload FROM session_checkpoints WHERE project_id = ?", (project,)
        ):
            notes = json.loads(payload)
            ids = notes.get("decision_ids") if isinstance(notes, dict) else None
            if not isinstance(ids, list) or any(type(value) is not int or value < 1 for value in ids):
                raise ValueError("Cannot verify checkpoint references.")
            for record in ids:
                eligible.pop(record, None)
    return eligible


def archive_candidates(connection: sqlite3.Connection, project: str, days: int) -> int:
    """Recompute the set under the caller's immediate write transaction."""
    if not connection.in_transaction:
        raise RuntimeError("Cleanup requires a write transaction.")
    selected = candidates(connection, project, days)
    connection.executemany(
        "INSERT INTO decision_archives(project_id, decision_id) VALUES (?, ?)",
        ((project, record) for record in selected),
    )
    return len(selected)
