import platform
from pathlib import Path

import typer

from ..diagnostics import Check, check_database, check_fts5, check_git, check_mcp, check_semantic
from ..project import default_database_path
from .context import DatabaseOption


def doctor(
    db: DatabaseOption = None,
    semantic: bool = typer.Option(False, "--semantic", help="Verify local model inference."),
    mcp: bool = typer.Option(False, "--mcp", help="Verify the local stdio handshake and tool list."),
) -> None:
    """Check local AgentMemory installation and setup."""
    worktree = Path.cwd()
    database = db or default_database_path()
    git = check_git(worktree)
    checks = [
        Check("INFO", "Python", f"{platform.python_version()} on {platform.system()}"),
        check_fts5(),
        check_database(database),
        git,
    ]
    if semantic:
        checks.append(check_semantic())
    if mcp:
        if git.status == "PASS":
            checks.append(check_mcp(worktree, database))
        else:
            checks.append(Check("FAIL", "MCP stdio", "Run from a Git worktree with Git available."))

    for check in checks:
        typer.echo(f"[{check.status}] {check.name} - {check.detail}")
    if any(check.status == "FAIL" for check in checks):
        raise typer.Exit(code=1)
