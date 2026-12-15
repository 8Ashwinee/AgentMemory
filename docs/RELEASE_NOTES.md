# AgentMemory v0.1.0rc1 — Local Project Memory for AI Coding Agents

Codex release candidate for Python 3.12+ under the MIT license

Carry a decision into a new coding session and see when the files behind it change. This preview adds a read-only health report, project-level TOML plugins, error editing, local preferences and opt-in scheduled backups. The seven-tool MCP contract remains unchanged.

## Try the preview

From the candidate checkout, run `uv sync --locked --python 3.12`, then `uv run agentmemory doctor --mcp`. Run `uv run agentmemory dashboard` in a Git worktree. Use **Memory health** for findings and **Plugins** to import an example from `examples/plugins`. For an existing project, back up the shared SQLite database before changing installations.

## What to test

1. Save a decision with source evidence and check it in a linked worktree.
2. Open a new session and resume with the checkpoint ID. Verify that a separate clone cannot retrieve it.
3. Enable the evidence rule and compare the dashboard with `agentmemory health --json`.
4. Schedule a backup and restore it into a separate file.

## Limitations

Scheduling runs while the dashboard or MCP server is active. Keep dashboard links, plaintext exports and SQLite snapshots private. Semantic search needs optional local model files. After PyPI publication, install with `uv tool install agentmemory-local==0.1.0rc1`.

On Windows the local candidate passed an authenticated Codex handoff using a checkpoint ID. Claude Code and Cursor authenticated handoffs are pending. In a synthetic Windows scan of 10,000 decisions, 500 known pairs were found in 1.29 seconds with allocation tracing enabled. Results vary by workload. See [benchmarks](https://github.com/emirhannavdar/AgentMemory/blob/main/docs/memory-health.md) and [contributing](https://github.com/emirhannavdar/AgentMemory/blob/main/CONTRIBUTING.md).
