import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from agentmemory.database.store import register_git_project
from agentmemory.evidence import capture_evidence
from agentmemory.project import resolve_git_project, run_git
from agentmemory.storage import add_decision, archive_decision, initialize_storage


FIXTURE_VERSION = "retrieval-v1"


@dataclass(frozen=True)
class Query:
    name: str
    text: str
    relevant: tuple[str, ...] = ()
    expects_review: bool = False


DECISIONS = {
    "busy": ("Retry SQLITE_BUSY", "Use exponential backoff when another writer holds a database lock."),
    "decision_history": (
        "Persistent decision memory",
        "Keep previous choices on disk across restarts so subsequent coding sessions can recover them.",
    ),
    "wal_backup": (
        "SQLite backup",
        "Use the online backup API to capture committed WAL pages while the database is open.",
    ),
    "isolated_clones": (
        "Independent clones",
        "Separate checkouts of the same Git origin get distinct project IDs. Linked worktrees share memory.",
    ),
    "token_filter": ("Secret filtering", "Reject recognizable credentials before writing decision text."),
    "stdin": ("MCP stdio", "Send structured tool messages over standard input and output."),
    "color": ("Dark color palette", "Change button shades to improve contrast."),
    "package_lock": ("Package dependencies", "Resolve tool versions from the lockfile."),
    "cache": ("Vector cache", "Reuse embeddings for unchanged decisions and invalidate them after edits."),
    "revision": ("Revision guard", "Compare the expected revision before allowing a concurrent edit."),
    "archive": ("Archived decisions", "Hide retired decisions from active search while retaining history."),
    "export": ("Export reports", "Generate a CSV file from the selected records."),
}

QUERIES = (
    Query("exact_error", "SQLITE_BUSY", ("busy",)),
    Query("exact_tool", "MCP stdio", ("stdin",)),
    Query("exact_feature", "Vector cache", ("cache",)),
    Query("english_paraphrase", "How can I pick up where I left off after closing the app?", ("decision_history",)),
    Query(
        "turkish_paraphrase",
        "Bir kodlama oturumunu kapattıktan sonra daha önce alınan kararları nasıl geri getirebilirim?",
        ("decision_history",),
    ),
    Query("turkish_backup", "Çalışan veritabanını kapatmadan nasıl yedekleyebilirim?", ("wal_backup",)),
    Query("credential_protection", "Keep passwords from ending up in saved notes", ("token_filter",)),
    Query("clone_isolation", "Do separate copies of one repository see each other's notes?", ("isolated_clones",)),
    Query("stale_evidence", "RETENTION_POLICY", expects_review=True),
    Query("conflicting_values", "REGION_POLICY", expects_review=True),
    Query("archived_hit", "RETIRED_FORMAT", ()),
    Query("foreign_hit", "OTHER_PROJECT_MARKER", ()),
    Query("no_match", "Thermal insulation for greenhouse windows", ()),
)


def build_worktree(path: Path) -> Path:
    path.mkdir()
    run_git(path, "init", "--quiet").check_returncode()
    evidence = path / "retention.txt"
    evidence.write_text("Keep events for 30 days.", encoding="utf-8")
    run_git(path, "add", "--", evidence.name).check_returncode()
    run_git(
        path, "-c", "user.name=AgentMemory Benchmark", "-c", "user.email=bench@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "-m", "Seed benchmark evidence",
    ).check_returncode()
    return evidence


def seed_database(database: Path, worktree: Path, source: Path) -> dict[str, int]:
    evidence = capture_evidence(worktree, [Path(source.name)])
    with closing(sqlite3.connect(database)) as connection, connection:
        initialize_storage(connection)
        project_id = register_git_project(connection, resolve_git_project(worktree))
        ids = {
            key: add_decision(connection, project_id=project_id, title=title, body=body)
            for key, (title, body) in DECISIONS.items()
        }
        ids["stale"] = add_decision(
            connection, project_id=project_id, title="RETENTION_POLICY", body="Keep events for 30 days.",
            evidence=evidence,
        )
        for value in ("east", "west"):
            ids[f"conflict_{value}"] = add_decision(
                connection, project_id=project_id, title="REGION_POLICY", body=f"Deploy in the {value} region.",
                decision_key="deploy.region", decision_value=value,
            )
        ids["archived"] = add_decision(
            connection, project_id=project_id, title="RETIRED_FORMAT", body="Use the old report format.",
        )
        ids["foreign"] = add_decision(
            connection, project_id="another-project", title="OTHER_PROJECT_MARKER",
            body="Never return this decision in another project.",
        )
        archive_decision(connection, project_id=project_id, decision_id=ids["archived"])
    return ids
