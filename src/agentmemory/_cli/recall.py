import sqlite3
from contextlib import contextmanager

import typer

from .._mcp.database import _read_database, _write_database
from ..database.store import register_git_project
from ..error_memory import delete_error, save_error, search_errors, update_error
from ..project import GitProject, default_database_path
from ..similarity import similar_decisions
from .context import DatabaseOption, ProjectOption, _existing_project_id, _project_scope


@contextmanager
def _memory(db, project, *, write=False, existing=False):
    database = (db or default_database_path()).resolve()
    scope = _project_scope(project)
    try:
        if write:
            if existing and not database.is_file():
                raise LookupError("Project memory not found.")
            with _write_database(database, create_parent=db is None) as connection:
                project_id = register_git_project(connection, scope) if isinstance(scope, GitProject) else scope
                yield connection, project_id
        else:
            with _read_database(database) as connection:
                if connection is None:
                    raise LookupError("Project memory not found.")
                yield connection, _existing_project_id(connection, scope)
    except (LookupError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    except (OSError, sqlite3.Error) as error:
        typer.echo("Could not access project memory.", err=True)
        raise typer.Exit(1) from error


def error_add(
    error: str = typer.Option(...), solution: str = typer.Option(...),
    db: DatabaseOption = None, project: ProjectOption = None,
):
    """Save a known error and its solution."""
    with _memory(db, project, write=True) as (connection, project_id):
        record = save_error(connection, project_id, error, solution)
    typer.echo(f"Saved error {record}")


def error_update(
    record_id: int = typer.Option(..., "--id", min=1, max=2**63 - 1),
    error: str | None = typer.Option(None), solution: str | None = typer.Option(None),
    db: DatabaseOption = None, project: ProjectOption = None,
):
    """Change the message, solution or both for an existing error."""
    if error is None and solution is None:
        raise typer.BadParameter("Provide --error or --solution.")
    with _memory(db, project, write=True, existing=True) as (connection, project_id):
        update_error(connection, project_id, record_id, error=error, solution=solution)
    typer.echo(f"Updated error {record_id}")


def error_delete(
    record_id: int = typer.Option(..., "--id", min=1, max=2**63 - 1),
    yes: bool = typer.Option(False, "--yes", help="Confirm permanent deletion."),
    db: DatabaseOption = None, project: ProjectOption = None,
):
    """Permanently delete an error and its solution."""
    if not yes:
        typer.echo("Permanent deletion requires --yes.", err=True)
        raise typer.Exit(2)
    with _memory(db, project, write=True, existing=True) as (connection, project_id):
        delete_error(connection, project_id, record_id)
    typer.echo(f"Deleted error {record_id}")


def error_search(
    query: str = typer.Option(...), limit: int = typer.Option(10, min=1, max=100),
    similar: bool = typer.Option(False, "--similar", help="Rank similar error messages by word overlap."),
    db: DatabaseOption = None, project: ProjectOption = None,
):
    """Find known errors by words in their description or solution."""
    with _memory(db, project) as (connection, project_id):
        matches = search_errors(connection, project_id, query, limit=limit, similar=similar)
    if not matches:
        typer.echo("No matching errors.")
    for item in matches:
        prefix = f"{item['score']}% overlap | " if similar else ""
        typer.echo(f"{prefix}Error {item['id']}: {item['error']}\nSolution: {item['solution']}")


def similar(
    decision_id: int = typer.Option(..., "--id", min=1, max=2**63 - 1),
    db: DatabaseOption = None, project: ProjectOption = None,
):
    """Suggest similar active decisions without merging records."""
    with _memory(db, project) as (connection, project_id):
        matches = similar_decisions(connection, project_id, decision_id)
    if not matches:
        typer.echo("No similar decisions.")
    for item in matches:
        typer.echo(f"{item['score']}%  #{item['id']}  {item['title']}")
