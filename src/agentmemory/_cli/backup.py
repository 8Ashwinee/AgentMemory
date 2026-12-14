import sqlite3
from pathlib import Path
from typing import Annotated

import typer

from ..database.backup import DatabaseCopyError, copy_database
from ..project import default_database_path
from .context import DatabaseOption


def backup(
    output: Annotated[Path, typer.Option("--output", help="Path for the new backup file.")],
    db: DatabaseOption = None,
) -> None:
    """Create a SQLite backup of the shared memory database."""
    _copy_database_or_exit(db or default_database_path(), output)
    typer.echo(f"Created backup at {output}")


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
