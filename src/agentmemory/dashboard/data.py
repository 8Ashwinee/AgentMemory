import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .._mcp.database import _read_database, _write_database
from ..conflicts import active_positions
from ..database.store import find_git_project_id, register_git_project
from ..error_memory import save_error, search_errors
from ..evidence import current_checkout, review_reasons
from ..exporters import Format, export_lines, renderer
from ..priority import priorities
from ..retention import DEFAULT_DAYS, candidates
from ..project import GitProject, ProjectResolutionError, resolve_git_project
from ..similarity import similar_decisions
from ..storage import (
    _CURRENT_REVISION, RevisionConflictError, add_decision, archive_decision, get_decision_evidence,
    list_decision_revisions, unarchive_decision, update_decision,
)


def _decisions(connection, project, tables, directory):
    archived = set()
    if "decision_archives" in tables:
        archived = {row[0] for row in connection.execute(
            "SELECT decision_id FROM decision_archives WHERE project_id = ?", (project,)
        )}
    positions = dict(active_positions(connection, project))
    scores = priorities(connection, project)
    topics = defaultdict(set)
    items = []
    checkout = None
    if "decision_evidence" in tables and connection.execute(
        "SELECT 1 FROM decision_evidence WHERE project_id = ? AND revision_number = 0", (project,)
    ).fetchone():
        try:
            checkout = current_checkout(directory)
        except ProjectResolutionError:
            pass
    revision_sql = _CURRENT_REVISION if "decision_revisions" in tables else "1"
    for decision_id, title, body, revision in connection.execute(
        f"SELECT d.id, d.title, d.body, {revision_sql} FROM decisions AS d "
        "WHERE d.project_id = ? ORDER BY d.id DESC", (project,)
    ):
        position = positions.get(decision_id)
        evidence = get_decision_evidence(connection, project, decision_id)
        reasons = []
        if evidence and decision_id not in archived:
            try:
                reasons = review_reasons(checkout, evidence) if checkout else ["Checkout unavailable."]
            except ProjectResolutionError:
                reasons = ["Git evidence could not be verified."]
        if position and not reasons:
            topics[position.key].add(position.value)
        items.append(dict(
            priority=scores[decision_id],
            id=str(decision_id), title=title, body=body, revision=revision, archived=decision_id in archived,
            key=position.key if position else None, value=position.value if position else None,
            commit=evidence.commit if evidence else None, reasons=reasons,
            files=[path for path, _ in evidence.files] if evidence else [],
        ))
    for item in items:
        item["conflict"] = not item["reasons"] and len(topics.get(item["key"], ())) > 1
    return items


def _resolve(connection, project, directory, fields):
    # Recheck the entire choice set under the writer lock before archiving any alternative.
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    choices = [
        item for item in _decisions(connection, project, tables, directory)
        if item["conflict"] and item["key"] == fields["key"]
    ]
    winner = next((item for item in choices if item["id"] == fields["id"]), None)
    versions = {item["id"]: item["revision"] for item in choices}
    if not winner or versions != fields["versions"]:
        raise RevisionConflictError("Conflict changed.")
    losers = [(project, int(item["id"])) for item in choices if item["value"] != winner["value"]]
    connection.executemany("INSERT INTO decision_archives(project_id, decision_id) VALUES (?, ?)", losers)
    return len(losers)


def _sessions(connection, project):
    rows = connection.execute(
        """
        SELECT session_id, checkpoint_id, git_commit, payload
        FROM session_checkpoints WHERE project_id = ? ORDER BY sequence DESC
        """, (project,)
    )
    sessions = {}
    for session, checkpoint, commit, payload in rows:
        sessions.setdefault(session, []).append(dict(
            id=checkpoint, commit=commit, notes=json.loads(payload),
        ))
    return [{"id": key, "checkpoints": checkpoints} for key, checkpoints in sessions.items()]


@dataclass(frozen=True)
class Dashboard:
    directory: Path
    scope: GitProject | str
    database: Path
    create_parent: bool = False

    def check_binding(self):
        if isinstance(self.scope, GitProject) and resolve_git_project(self.directory) != self.scope:
            raise ProjectResolutionError("Git project changed.")

    def read(self, history_id=None, *, similar_id=None):
        self.check_binding()
        name = self.scope if isinstance(self.scope, str) else Path(self.scope.common_dir).parent.name
        result = dict(project=name, decisions=[], sessions=[], errors=[])
        with _read_database(self.database) as connection:
            if connection is None:
                return [] if history_id or similar_id else result
            project = self.scope
            if isinstance(project, GitProject):
                project = find_git_project_id(connection, project)
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_schema WHERE type = 'table'"
            )}
            if history_id:
                if project is None or "decision_revisions" not in tables:
                    return []
                return list_decision_revisions(connection, project, history_id) or []
            if similar_id:
                if project is None or "decisions" not in tables:
                    return []
                return similar_decisions(connection, project, similar_id)
            if project is not None and "decisions" in tables:
                result["errors"] = search_errors(connection, project)
                result["decisions"] = _decisions(connection, project, tables, self.directory)
                ages = candidates(connection, project, DEFAULT_DAYS)
                for item in result["decisions"]:
                    item["archiveAge"] = ages.get(int(item["id"]))
                if "session_checkpoints" in tables:
                    result["sessions"] = _sessions(connection, project)
        return result

    def export(self, output_format: Format) -> dict:
        active = [item for item in self.read()["decisions"] if not item["archived"]]
        records = [
            dict(id=int(item["id"]), title=item["title"], body=item["body"])
            for item in reversed(active) if not item["conflict"] and not item["reasons"]
        ]
        content = "".join(export_lines(records, renderer(output_format, None)))
        return dict(content=content, count=len(records), skipped=len(active) - len(records))

    def related_errors(self, query: str, exclude_id: int | None = None):
        self.check_binding()
        if not isinstance(query, str) or not query.strip():
            raise ValueError
        with _read_database(self.database) as connection:
            if connection is None:
                return []
            project = self.scope
            if isinstance(project, GitProject):
                project = find_git_project_id(connection, project)
            if project is None:
                return []
            return search_errors(connection, project, query, similar=True, limit=5, exclude_id=exclude_id)

    def write(self, action, fields):
        self.check_binding()
        if action not in ("add", "error") and not self.database.is_file():
            raise LookupError("Database unavailable.")
        if action in ("add", "update"):
            title, body = fields["title"], fields["body"]
            if not isinstance(title, str) or not isinstance(body, str):
                raise ValueError
            if not title.strip() or not body.strip() or len(title) > 256 or len(body) > 16384:
                raise ValueError
        elif action not in ("archive", "restore", "resolve", "error"):
            raise ValueError
        with _write_database(self.database, create_parent=self.create_parent) as connection:
            project = self.scope
            if isinstance(project, GitProject):
                project = register_git_project(connection, project)
            if action == "resolve":
                return _resolve(connection, project, self.directory, fields)
            if action == "error":
                return save_error(connection, project, fields["error"], fields["solution"])
            if action == "add":
                return str(add_decision(connection, project_id=project, title=title.strip(), body=body.strip()))
            if action == "update":
                expected = fields["revision"]
                if type(expected) is not int or not str(fields["id"]).isdecimal():
                    raise ValueError
                decision_id = int(fields["id"])
                update_decision(
                    connection, project_id=project, decision_id=decision_id,
                    title=title, body=body, expected_revision=expected,
                )
                return str(decision_id)
            operation = archive_decision if action == "archive" else unarchive_decision
            operation(connection, project_id=project, decision_id=int(fields["id"]))
