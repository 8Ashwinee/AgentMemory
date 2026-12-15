import hashlib
import json
import sqlite3
from dataclasses import dataclass
from typing import TypedDict
from uuid import uuid4

from .secret_filter import reject_secrets
from .storage import get_decision


class CheckpointPayload(TypedDict):
    objective: str
    completed: list[str]
    remaining: list[str]
    blockers: list[str]
    decision_ids: list[int]


@dataclass(frozen=True)
class Checkpoint:
    checkpoint_id: str
    session_id: str
    git_commit: str | None
    payload: CheckpointPayload


def initialize_checkpoints(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS session_checkpoints (
            sequence INTEGER PRIMARY KEY,
            project_id TEXT NOT NULL REFERENCES git_projects(project_id),
            checkpoint_id TEXT NOT NULL UNIQUE,
            session_id TEXT NOT NULL,
            request_key TEXT NOT NULL,
            request_digest TEXT NOT NULL,
            git_commit TEXT,
            payload TEXT NOT NULL,
            UNIQUE (project_id, request_key)
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS session_checkpoints_latest
        ON session_checkpoints (project_id, session_id, sequence DESC)
        """
    )


def save_checkpoint(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    request_key: str,
    session_id: str | None,
    git_commit: str | None,
    payload: CheckpointPayload,
) -> Checkpoint:
    """Save a checkpoint in a caller-owned SQLite write transaction."""
    reject_secrets(
        request_key, payload["objective"], *payload["completed"],
        *payload["remaining"], *payload["blockers"],
    )
    initialize_checkpoints(connection)

    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(json.dumps([session_id, serialized]).encode()).hexdigest()
    receipt = connection.execute(
        """
        SELECT checkpoint_id, session_id, git_commit, request_digest
        FROM session_checkpoints
        WHERE project_id = ? AND request_key = ?
        """,
        (project_id, request_key),
    ).fetchone()
    if receipt is not None:
        if receipt[3] != digest:
            raise ValueError("Request key already used for a different checkpoint.")
        return Checkpoint(receipt[0], receipt[1], receipt[2], payload)

    if session_id is not None and find_checkpoint(
        connection, project_id, session_id=session_id
    ) is None:
        raise LookupError("Session not found.")
    if any(get_decision(connection, project_id, item) is None for item in payload["decision_ids"]):
        raise LookupError("A referenced decision was not found.")

    checkpoint = Checkpoint(uuid4().hex, session_id or uuid4().hex, git_commit, payload)
    connection.execute(
        """
        INSERT INTO session_checkpoints (
            project_id, checkpoint_id, session_id, request_key, request_digest, git_commit, payload
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id, checkpoint.checkpoint_id, checkpoint.session_id,
            request_key, digest, git_commit, serialized,
        ),
    )
    return checkpoint


def find_checkpoint(
    connection: sqlite3.Connection,
    project_id: str,
    *,
    session_id: str | None = None,
    checkpoint_id: str | None = None,
) -> Checkpoint | None:
    if (session_id is None) == (checkpoint_id is None):
        raise ValueError("Provide exactly one of session_id or checkpoint_id.")
    if connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'session_checkpoints'"
    ).fetchone() is None:
        return None

    if session_id is not None:
        row = connection.execute(
            """
            SELECT checkpoint_id, session_id, git_commit, payload
            FROM session_checkpoints
            WHERE project_id = ? AND session_id = ?
            ORDER BY sequence DESC LIMIT 1
            """,
            (project_id, session_id),
        ).fetchone()
    else:
        row = connection.execute(
            """
            SELECT checkpoint_id, session_id, git_commit, payload
            FROM session_checkpoints
            WHERE project_id = ? AND checkpoint_id = ?
            """,
            (project_id, checkpoint_id),
        ).fetchone()
    if row is None:
        return None
    return Checkpoint(row[0], row[1], row[2], json.loads(row[3]))
