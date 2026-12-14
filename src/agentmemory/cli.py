import sqlite3
from contextlib import closing
from itertools import groupby
from pathlib import Path
from typing import Annotated

import typer

from .conflicts import active_positions, conflict_reason, get_position, normalize_key
from .database.backup import DatabaseCopyError, copy_database
from .database.store import find_git_project_id, register_git_project
from .evidence import (
    DecisionEvidence,
    GitCheckout,
    capture_evidence,
    current_checkout,
    review_reasons,
)
from .project import (
    GitProject,
    ProjectResolutionError,
    default_database_path,
    resolve_git_project,
)
from .secret_filter import SecretDetectedError
from .semantic import SemanticSearchError, download_model, semantic_search
from .storage import (
    RevisionConflictError,
    SearchMatch,
    add_decision,
    archive_decision,
    decision_search_match,
    get_conflict_peers,
    get_decision,
    get_decision_evidence,
    initialize_storage,
    list_decision_revisions,
    purge_decision,
    search_decisions,
    unarchive_decision,
    update_decision,
)

app = typer.Typer()

DatabaseOption = Annotated[
    Path | None,
    typer.Option("--db", envvar="AGENTMEMORY_DB", help="Override the shared SQLite database path."),
]
ProjectOption = Annotated[
    str | None,
    typer.Option("--project", help="Explicit project ID. Defaults to the current Git worktree."),
]
EvidenceOption = Annotated[
    list[Path] | None,
    typer.Option("--evidence", help="Source file relative to the current directory. Repeat to add files."),
]
DecisionKeyOption = Annotated[str | None, typer.Option("--key", help="Shared decision key.")]
DecisionValueOption = Annotated[str | None, typer.Option("--value", help="Comparable decision value.")]


def _project_scope(project: str | None) -> str | GitProject:
    if project is not None:
        if not project.strip() or project.startswith("git:"):
            typer.echo("Use a non-empty project ID outside the reserved git: namespace.", err=True)
            raise typer.Exit(code=2)
        return project

    try:
        return resolve_git_project(Path.cwd())
    except (ProjectResolutionError, OSError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error


def _existing_project_id(connection: sqlite3.Connection, scope: str | GitProject) -> str:
    if isinstance(scope, str):
        return scope
    project_id = find_git_project_id(connection, scope)
    if project_id is None:
        raise LookupError("Project has no saved decisions.")
    return project_id


def _capture_sources(paths: list[Path] | None) -> DecisionEvidence | None:
    if not paths:
        return None
    try:
        return capture_evidence(Path.cwd(), paths)
    except (OSError, ProjectResolutionError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error


def _read_checkout() -> GitCheckout | None:
    try:
        return current_checkout(Path.cwd())
    except (OSError, ProjectResolutionError):
        return None


def _review(checkout: GitCheckout | None, evidence: DecisionEvidence) -> list[str]:
    if checkout is None:
        return ["Current Git worktree could not be verified."]
    try:
        return review_reasons(checkout, evidence)
    except ProjectResolutionError:
        return ["Current Git history could not be verified."]


def _show_provenance(evidence: DecisionEvidence) -> None:
    typer.echo(f"Git commit: {evidence.commit}")
    for path, _ in evidence.files:
        typer.echo(f"Source: {path!r}")


def _search_with_evidence(
    connection: sqlite3.Connection, project_id: str, query: str, limit: int, *, archived: bool
) -> list[SearchMatch]:
    return [
        decision_search_match(connection, project_id, decision, archived=archived)
        for decision in search_decisions(
            connection, project_id=project_id, query=query, limit=limit, archived=archived
        )
    ]


@app.callback()
def main() -> None:
    """Manage local project memory."""


@app.command()
def add(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    title: str = typer.Option(..., "--title", help="Decision title."),
    body: str = typer.Option(..., "--body", help="Decision text."),
    evidence: EvidenceOption = None,
    decision_key: DecisionKeyOption = None,
    decision_value: DecisionValueOption = None,
) -> None:
    scope = _project_scope(project)
    captured_evidence = _capture_sources(evidence)
    db_path = db if db is not None else default_database_path()
    try:
        if db is None:
            db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(db_path)) as connection:
            initialize_storage(connection)
            with connection:
                project_id = (
                    scope if isinstance(scope, str) else register_git_project(connection, scope)
                )
                decision_id = add_decision(
                    connection,
                    project_id=project_id,
                    title=title,
                    body=body,
                    evidence=captured_evidence,
                    decision_key=decision_key,
                    decision_value=decision_value,
                )
    except (SecretDetectedError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except (OSError, sqlite3.Error) as error:
        typer.echo("Could not save the decision to the memory database.", err=True)
        raise typer.Exit(code=1) from error

    typer.echo(f"Saved decision {decision_id}")

@app.command()
def get(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
    show_revision: bool = typer.Option(False, "--show-revision", help="Show the current revision."),
) -> None:
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=ro"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            decision = get_decision(
                connection, project_id, decision_id, include_revision=show_revision
            )
            evidence = (
                get_decision_evidence(connection, project_id, decision_id) if decision else None
            )
            peers = get_conflict_peers(connection, project_id, decision_id) if decision else []
            position = get_position(connection, project_id, decision_id) if decision else None
    except LookupError:
        decision = None
    except sqlite3.Error:
        typer.echo("Could not read the memory database.", err=True)
        raise typer.Exit(code=1)

    if decision is None:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)

    checkout = _read_checkout() if evidence is not None or peers else None
    reasons = _review(checkout, evidence) if evidence is not None else []
    if evidence is not None:
        typer.echo(f"Needs review: {' '.join(reasons)}" if reasons else "Evidence verified.")
        _show_provenance(evidence)
    if not reasons:
        conflict = conflict_reason(peers, lambda item: _review(checkout, item))
        if conflict:
            typer.echo(f"Needs review: {conflict}")
    if position is not None:
        typer.echo(f"Decision position: {position.key} = {position.value}")

    if show_revision:
        typer.echo(f"Revision: {decision['revision']}")
    typer.echo(decision["title"])
    typer.echo(decision["body"])

@app.command()
def update(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
    title: str = typer.Option(..., "--title", help="New decision title."),
    body: str = typer.Option(..., "--body", help="New decision text."),
    evidence: EvidenceOption = None,
    decision_key: DecisionKeyOption = None,
    decision_value: DecisionValueOption = None,
    expected_revision: int | None = typer.Option(
        None, "--expected-revision", min=1, max=2**63 - 1,
        help="Update only if this revision is still current.",
    ),
) -> None:
    scope = _project_scope(project)
    captured_evidence = _capture_sources(evidence)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=rw"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            initialize_storage(connection)
            update_decision(
                connection,
                project_id=project_id,
                decision_id=decision_id,
                title=title,
                body=body,
                evidence=captured_evidence,
                expected_revision=expected_revision,
                decision_key=decision_key,
                decision_value=decision_value,
            )
    except (SecretDetectedError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except RevisionConflictError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not update the memory database.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Updated decision {decision_id}")

@app.command()
def history(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=ro"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            revisions = list_decision_revisions(connection, project_id, decision_id)
            provenance = {
                revision["revision_number"]: get_decision_evidence(
                    connection, project_id, decision_id,
                    revision_number=int(revision["revision_number"]),
                )
                for revision in revisions or []
            }
            positions = {
                revision["revision_number"]: get_position(
                    connection, project_id, decision_id, revision=int(revision["revision_number"])
                )
                for revision in revisions or []
            }
    except LookupError:
        revisions = None
    except sqlite3.Error:
        typer.echo("Could not read decision history.", err=True)
        raise typer.Exit(code=1)

    if revisions is None:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)

    if not revisions:
        typer.echo("No previous revisions.")
        return

    for revision in revisions:
        typer.echo(f"Revision {revision['revision_number']}: {revision['title']}")
        typer.echo(revision["body"])
        position = positions[revision["revision_number"]]
        if position is not None:
            typer.echo(f"Decision position: {position.key} = {position.value}")
        evidence = provenance[revision["revision_number"]]
        if evidence is not None:
            _show_provenance(evidence)

@app.command()
def archive(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=rw"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            initialize_storage(connection)
            archive_decision(
                connection,
                project_id=project_id,
                decision_id=decision_id,
            )
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not archive the decision.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Archived decision {decision_id}")


@app.command()
def unarchive(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, max=2**63 - 1, help="Decision ID."),
) -> None:
    """Make an archived decision active again."""
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=rw"
    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            initialize_storage(connection)
            changed = unarchive_decision(connection, project_id=project_id, decision_id=decision_id)
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not unarchive the decision.", err=True)
        raise typer.Exit(code=1)

    if changed:
        typer.echo(f"Unarchived decision {decision_id}")
    else:
        typer.echo(f"Decision {decision_id} is already active.")


@app.command()
def purge(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, max=2**63 - 1, help="Decision ID."),
    yes: bool = typer.Option(False, "--yes", help="Confirm permanent deletion."),
) -> None:
    """Permanently delete a decision and its history."""
    if not yes:
        typer.echo("Permanent deletion requires --yes.", err=True)
        raise typer.Exit(code=2)

    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=rw"
    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            initialize_storage(connection)
            purge_decision(connection, project_id=project_id, decision_id=decision_id)
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not permanently delete the decision.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Purged decision {decision_id}")


@app.command()
def backup(
    output: Annotated[Path, typer.Option("--output", help="Path for the new backup file.")],
    db: DatabaseOption = None,
) -> None:
    """Create a SQLite backup of the shared memory database."""
    _copy_database_or_exit(db or default_database_path(), output)
    typer.echo(f"Created backup at {output}")


@app.command()
def restore(
    source: Annotated[Path, typer.Option("--from", help="Path to the SQLite backup file.")],
    db: DatabaseOption = None,
) -> None:
    """Restore a SQLite backup to a new memory database file."""
    destination = db or default_database_path()
    _copy_database_or_exit(source, destination)
    typer.echo(f"Restored database at {destination}")


def _copy_database_or_exit(source: Path, destination: Path) -> None:
    try:
        copy_database(source, destination)
    except (DatabaseCopyError, OSError) as error:
        typer.echo(f"Database copy failed. {error}", err=True)
        raise typer.Exit(code=1) from error
    except sqlite3.Error:
        typer.echo("Database copy failed. SQLite could not read or validate the database.", err=True)
        raise typer.Exit(code=1)


@app.command()
def conflicts(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    key: DecisionKeyOption = None,
) -> None:
    """List conflicting decision values for the current checkout."""
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=ro"
    try:
        key = normalize_key(key) if key is not None else None
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            entries = [
                (decision_id, position, get_decision_evidence(connection, project_id, decision_id))
                for decision_id, position in active_positions(connection, project_id, key)
            ]
    except LookupError:
        entries = []
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except sqlite3.Error as error:
        typer.echo("Could not read decision conflicts.", err=True)
        raise typer.Exit(code=1) from error

    checkout = _read_checkout() if any(evidence is not None for _, _, evidence in entries) else None
    found = False
    for topic, group in groupby(entries, key=lambda entry: entry[1].key):
        eligible = [
            (decision_id, position.value)
            for decision_id, position, evidence in group
            if evidence is None or not _review(checkout, evidence)
        ]
        if len({value for _, value in eligible}) < 2:
            continue
        found = True
        typer.echo(f"Conflicting values for {topic}")
        for decision_id, value in eligible:
            typer.echo(f"  Decision {decision_id}: {value!r}")
    if not found:
        typer.echo("No conflicting decisions.")


@app.command()
def semantic_setup() -> None:
    """Download and verify the optional offline search model."""
    try:
        directory = download_model()
    except SemanticSearchError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    typer.echo(f"Semantic model ready at {directory}")


@app.command()
def search(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    query: str = typer.Option(..., "--query", help="Words to search for."),
    limit: int = typer.Option(10, "--limit", min=1, max=100, help="Maximum results."),
    archived: bool = typer.Option(False, "--archived", help="Search only archived decisions."),
    semantic: bool = typer.Option(False, "--semantic", help="Rank by meaning using the offline CPU model."),
) -> None:
    """Search decisions in a project."""
    scope = _project_scope(project)
    db_uri = (db or default_database_path()).resolve().as_uri()

    try:
        with closing(sqlite3.connect(f"{db_uri}?mode=ro", uri=True)) as connection:
            connection.execute("BEGIN")
            project_id = _existing_project_id(connection, scope)
            search_ready = not semantic and connection.execute("PRAGMA user_version").fetchone()[0] >= 1
            if search_ready:
                decisions = _search_with_evidence(connection, project_id, query, limit, archived=archived)

        if semantic:
            decisions = semantic_search(f"{db_uri}?mode=ro", project_id, query, limit, archived=archived)
        elif not search_ready:
            with closing(sqlite3.connect(f"{db_uri}?mode=rw", uri=True)) as connection:
                initialize_storage(connection)
                connection.execute("BEGIN")
                decisions = _search_with_evidence(connection, project_id, query, limit, archived=archived)
    except LookupError:
        decisions = []
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except SemanticSearchError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except (OSError, sqlite3.Error) as error:
        typer.echo("Could not search the memory database.", err=True)
        raise typer.Exit(code=1) from error

    if not decisions:
        typer.echo("No matching decisions.")
        return

    checkout = _read_checkout() if any(evidence is not None or peers for _, evidence, peers in decisions) else None
    for decision, evidence, peers in decisions:
        reasons = _review(checkout, evidence) if evidence is not None else []
        if not reasons:
            conflict = conflict_reason(peers, lambda item: _review(checkout, item))
            if conflict:
                reasons.append(conflict)
        if reasons:
            typer.echo(f"{decision['id']}: Needs review. {' '.join(reasons)}")
            continue
        typer.echo(f"{decision['id']}: {decision['title']}")
        typer.echo(decision["body"])
