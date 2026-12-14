import sqlite3
from contextlib import closing

import typer

from ..conflicts import conflict_reason, get_position
from ..database.store import register_git_project
from ..project import default_database_path
from ..secret_filter import SecretDetectedError
from ..storage import (
    RevisionConflictError,
    add_decision,
    get_conflict_peers,
    get_decision,
    get_decision_evidence,
    initialize_storage,
    list_decision_revisions,
    update_decision,
)
from .context import (
    DatabaseOption,
    DecisionKeyOption,
    DecisionValueOption,
    EvidenceOption,
    ProjectOption,
    _capture_sources,
    _existing_project_id,
    _project_scope,
    _read_checkout,
    _review,
    _show_provenance,
)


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
            connection.execute("BEGIN IMMEDIATE")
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
