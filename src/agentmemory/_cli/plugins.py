import sqlite3
from contextlib import contextmanager
from pathlib import Path

import typer

from ..plugins.loader import parse, read_file
from ..plugins.registry import change, installed
from ..preferences import scope_key
from ..project import default_database_path
from .context import DatabaseOption, ProjectOption, _project_scope

plugin = typer.Typer(help="Manage local data-only TOML plugins.")


def project_key(db, project):
    return scope_key(db or default_database_path(), _project_scope(project))


@contextmanager
def _errors():
    try:
        yield
    except ValueError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(2) from error
    except (OSError, sqlite3.Error) as error:
        typer.echo("Cannot access plugin data.", err=True)
        raise typer.Exit(1) from error


@plugin.command()
def validate(path: Path):
    """Validate a template or rule without installing it."""
    with _errors():
        spec = parse(read_file(path))
        typer.echo(f"Valid {spec['type']} plugin (v{spec['version']})")


@plugin.command("list")
def list_plugins(db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        items = installed(project_key(db, project))
        if not items:
            typer.echo("No project plugins installed.")
        for item in items:
            state = "enabled" if item["enabled"] else "disabled"
            typer.echo(f"{item['name']}  {item['type']}  {state}")


@plugin.command()
def install(path: Path, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        name = change(project_key(db, project), "install", data=read_file(path))
        typer.echo(f"Installed {name} (disabled)")


@plugin.command()
def enable(name: str, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        typer.echo("Enabled " + change(project_key(db, project), "enable", name))


@plugin.command()
def disable(name: str, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        typer.echo("Disabled " + change(project_key(db, project), "disable", name))


@plugin.command()
def remove(name: str, yes: bool = typer.Option(False, "--yes"),
           db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        if not yes:
            raise ValueError("Plugin removal requires --yes.")
        typer.echo("Removed " + change(project_key(db, project), "remove", name))
