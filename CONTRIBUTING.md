# Contributing to AgentMemory

Use Git, uv and Python 3.12. Install the locked dependencies from a source checkout.

```text
uv sync --locked --python 3.12
uv run --locked --offline --no-sync pytest -q -rs
uv run --locked --offline --no-sync python scripts/check_clean_install.py
```

Core tests cover the CLI, SQLite storage, Git worktree isolation and the MCP stdio server. For changes to real model behavior, run the optional checks in the [CI guide](docs/ci.md). Use temporary Git worktrees, databases and synthetic credentials in fixtures.

Organize code by responsibility. Keep command and protocol handling separate from storage, Git logic and ranking. In a pull request, describe the user-visible behavior, the affected platforms and the checks you ran. Keep linked worktree and independent clone cases in mind when changing project identity or evidence checks.

When reporting a bug, include the AgentMemory revision, OS, reproduction steps and the relevant `agentmemory doctor` lines. Redact local paths, account details and any private decision content before posting.
