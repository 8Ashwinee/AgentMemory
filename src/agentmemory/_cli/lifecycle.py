import sqlite3
from contextlib import closing

import typer

from ..project import default_database_path
from ..storage import archive_decision, initialize_storage, purge_decision, unarchive_decision
from .context import DatabaseOption, ProjectOption, _existing_project_id, _project_scope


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
