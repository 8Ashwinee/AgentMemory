import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CachedEmbedding:
    fingerprint: bytes
    vector: bytes


def _cache_exists(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'decision_embeddings'"
    ).fetchone() is not None


def read_embeddings(
    connection: sqlite3.Connection, project_id: str, model_key: str
) -> dict[int, CachedEmbedding]:
    if not _cache_exists(connection):
        return {}
    return {
        decision_id: CachedEmbedding(fingerprint, vector)
        for decision_id, fingerprint, vector in connection.execute(
            """
            SELECT decision_id, fingerprint, vector FROM decision_embeddings
            WHERE project_id = ? AND model_key = ?
            """,
            (project_id, model_key),
        )
    }


def _initialize_cache(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE decision_embeddings (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            model_key TEXT NOT NULL,
            fingerprint BLOB NOT NULL,
            vector BLOB NOT NULL,
            PRIMARY KEY (project_id, decision_id),
            FOREIGN KEY (project_id, decision_id) REFERENCES decisions (project_id, id)
                ON DELETE CASCADE
        )
        """
    )
    connection.execute(
        """
        CREATE TRIGGER decision_embeddings_after_update
        AFTER UPDATE OF title, body ON decisions
        WHEN old.title IS NOT new.title OR old.body IS NOT new.body
        BEGIN
            DELETE FROM decision_embeddings
            WHERE project_id = old.project_id AND decision_id = old.id;
        END
        """
    )
    # Keep raw SQLite writes consistent even on connections with foreign keys disabled.
    connection.execute(
        """
        CREATE TRIGGER decision_embeddings_after_delete
        AFTER DELETE ON decisions
        BEGIN
            DELETE FROM decision_embeddings
            WHERE project_id = old.project_id AND decision_id = old.id;
        END
        """
    )


def save_embeddings(
    database: Path, project_id: str, model_key: str,
    embeddings: list[tuple[int, str, str, CachedEmbedding]],
) -> None:
    if not embeddings:
        return
    try:
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=rw", uri=True, timeout=0.15)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                if not _cache_exists(connection):
                    _initialize_cache(connection)
                connection.executemany(
                    """
                    INSERT INTO decision_embeddings (project_id, decision_id, model_key, fingerprint, vector)
                    SELECT project_id, id, ?, ?, ?
                    FROM decisions
                    WHERE project_id = ? AND id = ? AND title = ? AND body = ?
                    ON CONFLICT (project_id, decision_id) DO UPDATE SET
                        model_key = excluded.model_key,
                        fingerprint = excluded.fingerprint,
                        vector = excluded.vector
                    """,
                    (
                        (model_key, item.fingerprint, item.vector, project_id, decision_id, title, body)
                        for decision_id, title, body, item in embeddings
                    ),
                )
    except sqlite3.OperationalError as error:
        # A read-only or busy database can still serve results using the computed vectors.
        code = (getattr(error, "sqlite_errorcode", 0) or 0) & 0xFF
        if code not in (sqlite3.SQLITE_READONLY, sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_CANTOPEN):
            raise
