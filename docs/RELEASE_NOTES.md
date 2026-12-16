# AgentMemory v0.1.0rc3 — Git changes across sessions and workspaces

A teammate moved your cache module and removed a dependency while your agent was away. Resume a checkpoint to see committed changes and the decisions that cite those paths. Open Git Intelligence to follow exact renames, compare saved scans and review direct workspace dependencies.

## Try the candidate

Back up your database first. Use Python 3.12 or newer. Run `uv sync --locked` in the candidate checkout. In the target Git worktree run the following commands with the checkout path substituted.

```sh
uv run --project /path/to/AgentMemory agentmemory doctor --mcp
uv run --project /path/to/AgentMemory agentmemory git scan --limit 200
uv run --project /path/to/AgentMemory agentmemory git packages
uv run --project /path/to/AgentMemory agentmemory dashboard
```

After the PyPI upload, install with `uv tool install --upgrade agentmemory-local==0.1.0rc3`. Restart your agent and run `agentmemory doctor --mcp`. Refresh older discovery snapshots once. After a new commit repeat the same scan and run `agentmemory git compare`.

## Compatibility and limits

- Existing MCP clients keep their previous resume format. Set `request.include_changes` to true for committed changes. The dashboard shows them automatically.
- Ambiguous renames and incomplete history can stop a chain. Package links are static hints. Review evidence before changing a decision.
- Git scans stay local to the worktree. Linked worktrees can share decisions in the same database. Keep plaintext databases, backups and dashboard URLs private. Retrieved data can reach your configured model.
- This is a Codex preview. A successful stdio probe does not confirm an authenticated host session.

[Workflow examples](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0rc3/docs/git-history-intelligence.md) · [Context measurements](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0rc3/docs/git-context-benchmark.md)
