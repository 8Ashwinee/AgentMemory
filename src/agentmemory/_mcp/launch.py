from pathlib import Path


def server_args(worktree: Path, database: Path | None = None) -> list[str]:
    """Keep project files and PYTHONPATH out of the server's import path."""
    args = ["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree)]
    if database is not None:
        args.extend(["--db", str(database)])
    return args
