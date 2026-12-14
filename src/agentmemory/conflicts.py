import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from .evidence import DecisionEvidence
from .secret_filter import reject_secrets


@dataclass(frozen=True)
class DecisionPosition:
    key: str
    value: str


def normalize_key(key: str) -> str:
    key = key.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,63}", key):
        raise ValueError("Decision key must use 1–64 letters, digits, dots, underscores or hyphens.")
    return key


def normalize_value(value: str) -> str:
    reject_secrets(value)
    value = " ".join(value.casefold().split())
    if not 1 <= len(value) <= 128:
        raise ValueError("Decision value must contain 1–128 characters after normalization.")
    return value


def positions_available(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'decision_positions'"
    ).fetchone() is not None


def get_position(
    connection: sqlite3.Connection, project_id: str, decision_id: int, *, revision: int = 0
) -> DecisionPosition | None:
    if not positions_available(connection):
        return None
    row = connection.execute(
        """
        SELECT decision_key, decision_value FROM decision_positions
        WHERE project_id = ? AND decision_id = ? AND revision_number = ?
        """,
        (project_id, decision_id, revision),
    ).fetchone()
    return DecisionPosition(*row) if row else None


def write_position(
    connection: sqlite3.Connection, project_id: str, decision_id: int,
    position: DecisionPosition, *, revision: int = 0,
) -> None:
    connection.execute(
        """
        INSERT INTO decision_positions
        (project_id, decision_id, revision_number, decision_key, decision_value)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (project_id, decision_id, revision_number)
        DO UPDATE SET decision_value = excluded.decision_value
        """,
        (project_id, decision_id, revision, position.key, position.value),
    )


def active_positions(
    connection: sqlite3.Connection, project_id: str, key: str | None = None
) -> list[tuple[int, DecisionPosition]]:
    if not positions_available(connection):
        return []
    query = """
        SELECT p.decision_id, p.decision_key, p.decision_value
        FROM decision_positions AS p
        WHERE p.project_id = ? AND p.revision_number = 0
          AND NOT EXISTS (
              SELECT 1 FROM decision_archives AS a
              WHERE a.project_id = p.project_id AND a.decision_id = p.decision_id
          )
    """
    parameters = (project_id,)
    if key is not None:
        query += " AND p.decision_key = ?"
        parameters += (key,)
    rows = connection.execute(query + " ORDER BY p.decision_key, p.decision_id", parameters)
    return [(decision_id, DecisionPosition(key, value)) for decision_id, key, value in rows]


ConflictPeers = list[tuple[int, DecisionEvidence | None]]


def conflict_reason(
    peers: ConflictPeers, review: Callable[[DecisionEvidence], list[str]],
) -> str | None:
    for decision_id, evidence in peers:
        if evidence is None or not review(evidence):
            return f"Conflicting decision {decision_id} has a different value for the same key."
    return None
