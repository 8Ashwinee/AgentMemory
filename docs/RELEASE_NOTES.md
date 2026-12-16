# AgentMemory v0.1.0rc2 — Git Intelligence for Coding Agents

Start a session in an unfamiliar repository and ask when a dependency disappeared. An opt-in scan can point to the manifest and commit. A developer can review the evidence, save the reasoning as a decision and carry it into a later session.

## Try it from the candidate checkout

Use Python 3.12 or newer. Back up your existing SQLite database before switching installations. Run `uv sync --locked` in the AgentMemory checkout. From a separate target worktree, replace the example path below with that checkout.

```sh
uv run --project /path/to/AgentMemory agentmemory doctor --mcp
uv run --project /path/to/AgentMemory agentmemory git scan --limit 200
uv run --project /path/to/AgentMemory agentmemory git findings --kind dependency
uv run --project /path/to/AgentMemory agentmemory dashboard
```

Install the [published package](https://pypi.org/project/agentmemory-local/0.1.0rc2/) with `uv tool install agentmemory-local==0.1.0rc2`. Existing RC1 users can use `uv tool install --upgrade agentmemory-local==0.1.0rc2`. Restart the agent and verify the target installation with `agentmemory doctor --mcp`.

## What to try

- Open Git Intelligence in the dashboard. Check a finding against the commit before saving a decision. Each linked worktree keeps its own scan and shares reviewed memory with the same Git project in the same database.
- Stage a new Python module, change an import again and run `agentmemory git scan --uncommitted`. New files show staged content. Existing tracked paths show working edits. This preview leaves the saved snapshot unchanged.
- Use Quick start and Agents to inspect project-local client registrations. A registration alone cannot verify a signed-in session.
- Ask a connected client to use `git_overview`, `git_findings` and `git_explain`. These three read-only tools query a saved scan. The existing seven memory tools remain available.

## Limits and privacy

A scan covers a bounded history window. Missing evidence can reflect incomplete history or excluded paths. Treat repository text as untrusted. Review findings before sharing them with a model. Local databases and backups are plaintext. Keep dashboard links private. Use `agentmemory git clear` to remove scans and review links across all worktrees of this project. Human records remain and backups can retain copies.

See the [Git Intelligence guide](https://github.com/emirhannavdar/AgentMemory/blob/main/docs/git-history-intelligence.md) and [contribution guide](https://github.com/emirhannavdar/AgentMemory/blob/main/CONTRIBUTING.md).
