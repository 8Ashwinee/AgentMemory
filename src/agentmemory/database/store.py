import sqlite3
from http.client import HTTPException


def initialize_storage(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL
        )
        """
    )

    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS decisions_project_id_id_unique
        ON decisions (project_id, id)
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_revisions (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            revision_number INTEGER NOT NULL CHECK (revision_number >= 1),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (project_id, decision_id, revision_number),
            FOREIGN KEY (project_id, decision_id)
                REFERENCES decisions (project_id, id)
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_archives (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (project_id, decision_id),
            FOREIGN KEY (project_id, decision_id)
                REFERENCES decisions (project_id, id)
        )
        """
    )

    _initialize_decision_search(connection)


def _initialize_decision_search(connection: sqlite3.Connection) -> None:
    if connection.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return

    connection.execute("BEGIN IMMEDIATE")
    with connection:
        # Another process may have upgraded the database before we got the lock.
        if connection.execute("PRAGMA user_version").fetchone()[0] >= 1:
            return

        connection.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS decision_search USING fts5(
                title,
                body,
                content='decisions',
                content_rowid='id'
            )
            """
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS decisions_search_after_insert
            AFTER INSERT ON decisions
            BEGIN
                INSERT INTO decision_search(rowid, title, body)
                VALUES (new.id, new.title, new.body);
            END
            """
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS decisions_search_after_update
            AFTER UPDATE OF title, body ON decisions
            BEGIN
                INSERT INTO decision_search(decision_search, rowid, title, body)
                VALUES ('delete', old.id, old.title, old.body);

                INSERT INTO decision_search(rowid, title, body)
                VALUES (new.id, new.title, new.body);
            END
            """
        )
        connection.execute(
            """
            CREATE TRIGGER IF NOT EXISTS decisions_search_after_delete
            AFTER DELETE ON decisions
            BEGIN
                INSERT INTO decision_search(decision_search, rowid, title, body)
                VALUES ('delete', old.id, old.title, old.body);
            END
            """
        )
        connection.execute(
            "INSERT INTO decision_search(decision_search) VALUES ('rebuild')"
        )
        connection.execute("PRAGMA user_version = 1")


def createDecision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    title: str,
    body: str,
):
    cursor = connection.execute(
        """
        INSERT INTO decisions (project_id, title, body)
        VALUES (?, ?, ?)
        """,
        (project_id, title, body),
    )

    return cursor.lastrowid
