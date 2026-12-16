import sqlite3
from http.client import HTTPException
from uuid import uuid4

from ..project import GitProject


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
        CREATE INDEX IF NOT EXISTS decisions_project_title
        ON decisions (project_id, title)
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_id_floor (
            singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
            last_purged_id INTEGER NOT NULL CHECK (last_purged_id > 0)
        )
        """
    )
    connection.execute(
        """
        CREATE TRIGGER IF NOT EXISTS decisions_prevent_purged_id_reuse
        AFTER INSERT ON decisions
        WHEN new.id <= (SELECT last_purged_id FROM decision_id_floor WHERE singleton = 1)
        BEGIN
            SELECT RAISE(ABORT, 'Decision ID is reserved by purge history');
        END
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

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_evidence (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            revision_number INTEGER NOT NULL CHECK (revision_number >= 0),
            git_commit TEXT NOT NULL,
            sources TEXT NOT NULL,
            PRIMARY KEY (project_id, decision_id, revision_number),
            FOREIGN KEY (project_id, decision_id)
                REFERENCES decisions (project_id, id)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_positions (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            revision_number INTEGER NOT NULL CHECK (revision_number >= 0),
            decision_key TEXT NOT NULL,
            decision_value TEXT NOT NULL,
            PRIMARY KEY (project_id, decision_id, revision_number),
            FOREIGN KEY (project_id, decision_id) REFERENCES decisions (project_id, id)
        )
        """
    )
    connection.execute(
        """
        CREATE INDEX IF NOT EXISTS decision_positions_current_topic
        ON decision_positions (project_id, decision_key, decision_id)
        WHERE revision_number = 0
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_activity (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            touched_at INTEGER NOT NULL,
            PRIMARY KEY (project_id, decision_id),
            FOREIGN KEY (project_id, decision_id) REFERENCES decisions(project_id, id)
                ON DELETE CASCADE
        )
        """
    )
    from ..error_memory import initialize_errors
    from ..git_intelligence.decision_links.store import initialize
    initialize_errors(connection)
    initialize(connection)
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
        INSERT INTO decisions (id, project_id, title, body)
        VALUES (
            MAX(
                COALESCE((SELECT MAX(id) FROM decisions), 0),
                COALESCE((SELECT last_purged_id FROM decision_id_floor WHERE singleton = 1), 0)
            ) + 1,
            ?, ?, ?
        )
        """,
        (project_id, title, body),
    )

    return cursor.lastrowid


def find_git_project_id(
    connection: sqlite3.Connection, project: GitProject
) -> str | None:
    registry = connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'git_projects'"
    ).fetchone()
    if registry is None:
        return None

    row = connection.execute(
        """
        SELECT project_id FROM git_projects
        WHERE common_dir = ? AND device = ? AND inode = ?
        """,
        (project.common_dir, project.device, project.inode),
    ).fetchone()
    return None if row is None else row[0]


def initialize_git_projects(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS git_projects (
            project_id TEXT NOT NULL PRIMARY KEY,
            common_dir TEXT NOT NULL,
            device TEXT NOT NULL,
            inode TEXT NOT NULL,
            UNIQUE (common_dir, device, inode)
        )
        """
    )


def register_git_project(connection: sqlite3.Connection, project: GitProject) -> str:
    initialize_git_projects(connection)
    connection.execute(
        """
        INSERT INTO git_projects (project_id, common_dir, device, inode)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (common_dir, device, inode) DO NOTHING
        """,
        (f"git:{uuid4().hex}", project.common_dir, project.device, project.inode),
    )
    project_id = find_git_project_id(connection, project)
    if project_id is None:
        raise RuntimeError("Could not register the Git project.")
    return project_id
