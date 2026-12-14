import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Annotated

import typer

from .database.store import find_git_project_id, register_git_project
from .project import (
    GitProject,
    ProjectResolutionError,
    default_database_path,
    resolve_git_project,
)
from .storage import (
    add_decision,
    archive_decision,
    get_decision,
    initialize_storage,
    list_decision_revisions,
    search_decisions,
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


@app.callback()
def main() -> None:
    """Manage local project memory."""


@app.command()
def add(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    title: str = typer.Option(..., "--title", help="Decision title."),
    body: str = typer.Option(..., "--body", help="Decision text."),
) -> None:
    scope = _project_scope(project)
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
                )
    except (OSError, sqlite3.Error) as error:
        typer.echo("Could not save the decision to the memory database.", err=True)
        raise typer.Exit(code=1) from error

    typer.echo(f"Saved decision {decision_id}")

@app.command()
def get(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    scope = _project_scope(project)
    db_uri = f"{(db or default_database_path()).resolve().as_uri()}?mode=ro"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            decision = get_decision(connection, project_id, decision_id)
    except LookupError:
        decision = None
    except sqlite3.Error:
        typer.echo("Could not read the memory database.", err=True)
        raise typer.Exit(code=1)

    if decision is None:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)

    typer.echo(decision["title"])
    typer.echo(decision["body"])

@app.command()
def update(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
    title: str = typer.Option(..., "--title", help="New decision title."),
    body: str = typer.Option(..., "--body", help="New decision text."),
) -> None:
    scope = _project_scope(project)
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
            )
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
            project_id = _existing_project_id(connection, scope)
            revisions = list_decision_revisions(connection, project_id, decision_id)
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
def search(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    query: str = typer.Option(..., "--query", help="Words to search for."),
    limit: int = typer.Option(10, "--limit", min=1, max=100, help="Maximum results."),
) -> None:
    """Search active decisions in a project."""
    scope = _project_scope(project)
    db_uri = (db or default_database_path()).resolve().as_uri()

    try:
        with closing(sqlite3.connect(f"{db_uri}?mode=ro", uri=True)) as connection:
            project_id = _existing_project_id(connection, scope)
            search_ready = connection.execute("PRAGMA user_version").fetchone()[0] >= 1
            if search_ready:
                decisions = search_decisions(
                    connection, project_id=project_id, query=query, limit=limit
                )

        if not search_ready:
            with closing(sqlite3.connect(f"{db_uri}?mode=rw", uri=True)) as connection:
                initialize_storage(connection)
                decisions = search_decisions(
                    connection, project_id=project_id, query=query, limit=limit
                )
    except LookupError:
        decisions = []
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    except sqlite3.Error as error:
        typer.echo("Could not search the memory database.", err=True)
        raise typer.Exit(code=1) from error

    if not decisions:
        typer.echo("No matching decisions.")
        return

    for decision in decisions:
        typer.echo(f"{decision['id']}: {decision['title']}")
        typer.echo(decision["body"])
