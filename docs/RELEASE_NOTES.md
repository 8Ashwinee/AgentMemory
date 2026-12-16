# AgentMemory 0.1.0

Review decisions before editing a file, trace changes to Git commits and resume a checkpoint in a new agent session. The CLI, twelve MCP tools and local dashboard share SQLite project memory. No paid embedding service is required.

## Install or upgrade

Use Python 3.12+, Git and uv. Back up an existing database with `agentmemory backup --output before-upgrade.sqlite3` in a private directory outside the repository. Specify the same custom `--db` if applicable. After the PyPI upload, install the release and run the following in a Git project.

```sh
uv tool install --upgrade agentmemory-local==0.1.0
agentmemory doctor --mcp
agentmemory git scan --dry-run
agentmemory git scan --limit 200
agentmemory git onboarding
```

Restart your agent after upgrading. Refresh older scan caches once. Recheck stale evidence before relying on a decision. Restore a full backup to a new file with `agentmemory restore --from before-upgrade.sqlite3 --db recovered.sqlite3`.

## Changes since RC4

- Credential filtering now covers database URLs with driver suffixes and password-only Redis URLs. Review existing data separately. Stored records and backups remain plaintext.
- Regression coverage includes legacy search index recovery, scheduled backups and project isolation. No manual schema migration is required.

Git observations can be incomplete. A revert cannot establish intent by itself. Connected agents may send retrieved data to their configured models. Live Claude Code and Cursor handoffs remain unverified.

[Setup](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0/docs/agent-setup.md) · [Preflight](https://github.com/emirhannavdar/AgentMemory/blob/v0.1.0/docs/preflight.md)
