"""Local Git Intelligence commands. No implicit scan on read."""

import json
import sqlite3
from pathlib import Path
from typing import Annotated

import typer

from ..dashboard.data import Dashboard
from ..git_intelligence import service
from ..git_intelligence.local import local_changes
from ..git_intelligence.reader import ScanError
from ..git_intelligence.scan import options
from ..project import ProjectResolutionError, default_database_path, resolve_git_project
from .context import DatabaseOption

git = typer.Typer(
    help="Discover committed code and Git changes locally. Clear derived data with git clear."
)
Json = Annotated[bool, typer.Option("--json")]


def run(db, as_json, action):
    try:
        root = Path.cwd()
        memory = Dashboard(
            root, resolve_git_project(root), (db or default_database_path()).resolve(), db is None
        )
        result = action(memory)
        typer.echo(json.dumps(result, ensure_ascii=as_json, indent=None if as_json else 2))
    except (OSError, ValueError, sqlite3.Error, ProjectResolutionError, LookupError) as error:
        message = (
            str(error)
            if isinstance(error, (ScanError, ProjectResolutionError))
            else ("Cannot complete Git operation. Check input, permissions, storage and the checkout.")
        )
        typer.echo(json.dumps({"error": message}) if as_json else message, err=not as_json)
        raise typer.Exit(1) from error


@git.command()
def scan(
    db: DatabaseOption = None,
    limit: int = 200,
    quick: bool = False,
    prefix: str = "",
    exclude: str = "",
    dry_run: bool = False,
    uncommitted: bool = False,
    auto: bool = False,
    as_json: Json = False,
):
    """Scan HEAD. Use --uncommitted to preview working edits and staged additions without saving."""

    def execute(memory):
        config = options(limit, prefix, quick, auto, exclude)
        if dry_run:
            return dict(**config, source="tracked local files" if uncommitted else "HEAD", dry_run=True)
        return local_changes(memory, config) if uncommitted else service.scan(memory, **config)

    run(db, as_json, execute)


@git.command()
def status(db: DatabaseOption = None, as_json: Json = False):
    """Show scan scope, freshness and coverage."""
    run(db, as_json, service.status)


@git.command()
def overview(db: DatabaseOption = None, as_json: Json = False):
    """Show a bounded summary of the current checkout."""
    from ..git_intelligence.summary import summary

    run(db, as_json, lambda m: summary(m, budget=8192))


@git.command()
def findings(db: DatabaseOption = None, kind: str = "", package: str = "", as_json: Json = False):
    """Inspect findings, IDs, source references and review states."""
    run(db, as_json, lambda m: service.report(m, kind=kind, package=package))


@git.command()
def compare(db: DatabaseOption = None, kind: str = "", as_json: Json = False):
    """Compare the last two saved scans of this worktree."""
    from ..git_intelligence.comparison import compare as compare_scans
    run(db, as_json, lambda m: compare_scans(m, kind))


@git.command()
def explain(file: Annotated[str, typer.Option("--file")], db: DatabaseOption = None, as_json: Json = False):
    """Look up a repository-relative file in the saved scan."""
    run(db, as_json, lambda m: service.report(m, file=file))


@git.command()
def refresh(db: DatabaseOption = None, as_json: Json = False):
    """Refresh the last approved scope."""
    run(db, as_json, service.refresh)


@git.command()
def review(
    key: str,
    action: str,
    title: str = "",
    body: str = "",
    record: int | None = None,
    decision_key: str | None = None,
    decision_value: str | None = None,
    db: DatabaseOption = None,
    as_json: Json = False,
):
    """Choose dismiss, decision, link (--record) or error (only with a verified solution)."""
    run(
        db,
        as_json,
        lambda m: service.review(m, key, action, title, body, record, decision_key, decision_value),
    )


@git.command()
def clear(db: DatabaseOption = None, yes: bool = False, as_json: Json = False):
    """Clear project scans and review links across worktrees. Keep human records and backups."""
    if not yes:
        if as_json:
            typer.echo('{"error":"Pass --yes to clear project scans."}')
            raise typer.Exit(2)
        typer.confirm(
            "Clear derived data for all linked worktrees? Saved records and backups remain.", abort=True
        )
    run(db, as_json, service.clear)
