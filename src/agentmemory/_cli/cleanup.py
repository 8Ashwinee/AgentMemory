import sqlite3
from pathlib import Path

import typer

from .._mcp.database import _read_database, _write_database
from ..project import GitProject, default_database_path
from ..retention import DEFAULT_DAYS, archive_candidates, candidates
from .context import DatabaseOption, ProjectOption, _existing_project_id, _project_scope


def _evaluate(path: Path, scope: GitProject | str, days: int, apply: bool) -> int:
    if not path.exists():
        return 0
    database = _write_database(path, create_parent=False) if apply else _read_database(path)
    with database as connection:
        if connection is None:
            return 0
        try:
            project = _existing_project_id(connection, scope)
        except LookupError:
            return 0
        if apply:
            return archive_candidates(connection, project, days)

        matches = candidates(connection, project, days)
        for record, age in matches.items():
            title, = connection.execute(
                "SELECT title FROM decisions WHERE project_id = ? AND id = ?",
                (project, record),
            ).fetchone()
            typer.echo(f"#{record} ({age} days) {title!r}")
        return len(matches)


def run_cleanup(path: Path, scope: GitProject | str, days: int, *, apply: bool) -> None:
    try:
        count = _evaluate(path, scope, days, apply)
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as error:
        typer.echo("Could not safely evaluate the archive policy.", err=True)
        raise typer.Exit(1) from error
    if apply:
        typer.echo(f"Archived decisions: {count}")
    else:
        typer.echo(f"Eligible decisions: {count}. Preview only. Use --apply to archive.")


def cleanup(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    days: int = typer.Option(DEFAULT_DAYS, min=1, max=36500, help="Minimum days since the last write."),
    apply: bool = typer.Option(False, "--apply", help="Archive eligible decisions in this project."),
) -> None:
    """Preview old decisions without keys, source evidence or checkpoint references."""
    run_cleanup((db or default_database_path()).resolve(), _project_scope(project), days, apply=apply)
