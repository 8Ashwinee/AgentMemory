import typer

from ..git_intelligence.service import report
from ..git_intelligence.workspaces.graph import inventory
from .context import DatabaseOption
from .git import git, Json, run


@git.command()
def packages(db: DatabaseOption = None, as_json: Json = False):
    """List scanned packages and internal dependency edges."""
    run(db, as_json, lambda m: inventory(report(m)))


@git.command()
def dependencies(package: str = typer.Option(..., "--package"), db: DatabaseOption = None, as_json: Json = False):
    """Inspect a package by relative directory. Use . for the root."""
    run(db, as_json, lambda m: inventory(report(m), package))
