import sys
from enum import Enum
from pathlib import Path

import typer

from ..client_config import SetupError, register_client, worktree_root
from ..diagnostics import installation_checks
from ..embedding_model import SemanticSearchError, download_model
from ..project import default_database_path
from .context import DatabaseOption
from .doctor import report_checks


class Client(str, Enum):
    codex = "codex"
    claude = "claude"


def setup(
    client: Client = typer.Option(..., "--client", help="Local coding agent to configure."),
    worktree: Path = typer.Option(Path("."), "--worktree", help="Target project's Git worktree."),
    db: DatabaseOption = None,
    semantic: bool = typer.Option(False, "--semantic", help="Prepare and verify the optional local model."),
) -> None:
    """Set up a worktree's MCP registration and run local diagnostics."""
    try:
        root = worktree_root(worktree)
        database = (db or default_database_path()).resolve()
        if semantic:
            download_model()

        report_checks(installation_checks(root, database, semantic=semantic, mcp=True))
        arguments = ["-m", "agentmemory.mcp_server", "--worktree", str(root)]
        if db is not None:
            arguments += ["--db", str(database)]
        config, changed = register_client(client.value, root, sys.executable, arguments)
    except (SetupError, SemanticSearchError, OSError, RuntimeError, ValueError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error

    action = "Registered" if changed else "Verified existing registration for"
    typer.echo(f"{action} AgentMemory in {config}")
    typer.echo("Reload the project session to use AgentMemory and approve the server if prompted.")
