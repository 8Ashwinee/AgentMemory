from pathlib import Path

import typer

from ..diagnostics import Check, installation_checks
from ..project import default_database_path
from .context import DatabaseOption


def doctor(
    db: DatabaseOption = None,
    semantic: bool = typer.Option(False, "--semantic", help="Verify local model inference."),
    mcp: bool = typer.Option(False, "--mcp", help="Verify the local stdio handshake and tool list."),
) -> None:
    """Check local AgentMemory installation and setup."""
    report_checks(installation_checks(Path.cwd(), db or default_database_path(), semantic=semantic, mcp=mcp))


def report_checks(checks: list[Check]) -> None:
    for check in checks:
        typer.echo(f"[{check.status}] {check.name} - {check.detail}")
    if any(check.status == "FAIL" for check in checks):
        raise typer.Exit(code=1)
