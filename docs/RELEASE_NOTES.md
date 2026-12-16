# AgentMemory v0.1.0rc4 — Review project evidence before editing

Use git_onboarding to understand a project. Before editing, call git_preflight with the intended files. The local report joins reviewed decisions, explicit error links, possible reversals, dependencies and test hints. Open Git Intelligence to manage evidence and explore hotspots. New links survive a scan refresh. Reconfirm them after editing the decision.

## Try the candidate

Back up your database first. Use Python 3.12 or newer. Run `uv sync --locked` in the candidate checkout. In the target Git worktree run the following commands with the checkout path substituted.

```sh
uv run --project /path/to/AgentMemory agentmemory doctor --mcp
uv run --project /path/to/AgentMemory agentmemory git scan --limit 200
uv run --project /path/to/AgentMemory agentmemory git onboarding
uv run --project /path/to/AgentMemory agentmemory git preflight --file pyproject.toml
uv run --project /path/to/AgentMemory agentmemory dashboard
```

After the PyPI upload, install with `uv tool install --upgrade agentmemory-local==0.1.0rc4`. Restart your agent and run `agentmemory doctor --mcp`. Refresh older discovery snapshots once. After a new commit repeat the same scan and run `agentmemory git compare`.

## Compatibility and limits

- Existing MCP clients keep their previous resume format. Set `request.include_changes` to true for committed changes. The dashboard shows them automatically.
- Ambiguous renames and incomplete history can stop a chain. Package links are static hints. Review evidence before changing a decision.
- Git scans stay local to the worktree. Linked worktrees can share decisions in the same database. Keep plaintext databases, backups and dashboard URLs private. Retrieved data can reach your configured model.
- This is a Codex preview. A successful stdio probe does not confirm an authenticated host session.

[Workflow examples](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0rc4/docs/preflight.md) · [Context measurements](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0rc4/docs/preflight-benchmark.md)
