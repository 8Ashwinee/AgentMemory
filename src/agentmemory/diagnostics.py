import asyncio
import os
import platform
import sqlite3
import sys
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from .embedding_model import SemanticSearchError, _load_encoder, model_directory
from .project import ProjectResolutionError, resolve_git_project, run_git


@dataclass(frozen=True)
class Check:
    status: Literal["PASS", "INFO", "WARN", "FAIL"]
    name: str
    detail: str


def check_fts5() -> Check:
    try:
        with closing(sqlite3.connect(":memory:")) as connection:
            connection.execute("CREATE VIRTUAL TABLE probe USING fts5(body)")
            connection.execute("INSERT INTO probe (body) VALUES (?)", ("AgentMemory diagnostic",))
            result = connection.execute(
                "SELECT body FROM probe WHERE probe MATCH ?", ("diagnostic",)
            ).fetchone()
    except sqlite3.Error:
        result = None
    if result != ("AgentMemory diagnostic",):
        return Check("FAIL", "SQLite FTS5", f"SQLite {sqlite3.sqlite_version} could not run an FTS5 query.")
    return Check("PASS", "SQLite FTS5", f"SQLite {sqlite3.sqlite_version} ran an in-memory FTS5 query.")


def check_database(path: Path) -> Check:
    try:
        path = path.resolve()
        path.stat()
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=1)) as connection:
            decisions = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'decisions'"
            ).fetchone()
            columns = {row[1] for row in connection.execute("PRAGMA table_info('decisions')")}
            if decisions is None or not {"id", "project_id", "title", "body"} <= columns:
                return Check("FAIL", "Database", f"AgentMemory decision schema is missing in {path}")
            if connection.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                return Check("FAIL", "Database", f"SQLite integrity check failed for {path}")
            index = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'decision_search'"
            ).fetchone()
    except FileNotFoundError:
        return Check("INFO", "Database", f"No database exists at {path}")
    except (OSError, RuntimeError, ValueError, sqlite3.Error):
        return Check("FAIL", "Database", f"Could not read or check SQLite at {path}")
    if index is None:
        return Check("WARN", "Database", f"Readable legacy database at {path}. CLI search can build its index.")
    return Check("PASS", "Database", f"AgentMemory schema and SQLite quick check passed at {path}")


def check_git(worktree: Path) -> Check:
    try:
        git = run_git(worktree, "--version")
    except ProjectResolutionError as error:
        return Check("WARN", "Git", str(error))
    if git.returncode:
        return Check("WARN", "Git", "Could not check Git. Explicit --project selection is available.")

    version = git.stdout.decode(errors="replace").strip()
    try:
        resolve_git_project(worktree)
    except ProjectResolutionError as error:
        return Check("WARN", "Git", f"{version}. {error}")
    return Check("PASS", "Git", f"{version}. Current worktree could be resolved.")


def check_semantic() -> Check:
    try:
        directory = model_directory()
        _load_encoder(directory).encode(["query: AgentMemory diagnostic"])
    except SemanticSearchError as error:
        return Check("FAIL", "Semantic search", str(error))
    except (OSError, RuntimeError, ValueError):
        return Check("FAIL", "Semantic search", "Could not read the local model directory.")
    return Check("PASS", "Semantic search", f"Local CPU inference succeeded using {directory}")


async def _probe_mcp(worktree: Path, database: Path) -> tuple[str, set[str]]:
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client

    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database)],
        cwd=worktree,
    )
    # The SDK subprocess needs a real file descriptor even when CLI output is captured.
    with open(os.devnull, "w") as errlog:
        transport = stdio_client(parameters, errlog=errlog)
        async with asyncio.timeout(20):
            async with Client(transport, read_timeout_seconds=10) as client:
                tools = await client.list_tools()
                return client.protocol_version, {tool.name for tool in tools.tools}


def check_mcp(worktree: Path, database: Path) -> Check:
    try:
        database = database.resolve()
        if sys.platform == "win32":
            from ._mcp.stdio_probe import probe_legacy_stdio

            protocol, tools = probe_legacy_stdio(worktree, database)
        else:
            protocol, tools = asyncio.run(_probe_mcp(worktree, database))
    except Exception:
        return Check("FAIL", "MCP stdio", "Local server handshake failed. Check the worktree and Python environment.")
    expected = {"memory_store", "memory_get", "memory_search", "session_checkpoint", "session_resume"}
    if not expected <= tools:
        return Check("FAIL", "MCP stdio", "Local server responded but required tools are missing.")
    return Check("PASS", "MCP stdio", f"Protocol {protocol}. All {len(expected)} required tools are available.")


def installation_checks(worktree: Path, database: Path, *, semantic: bool, mcp: bool) -> list[Check]:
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
    return checks
