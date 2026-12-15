# AgentMemory

Save project decisions and resume a coding session in the same Git project. AgentMemory provides a SQLite store, a local dashboard and a seven-tool MCP stdio server. Linked worktrees share memory. Independent clones have separate identities.

## Install the release candidate

Use Python 3.12 or newer, Git and a persistent virtual environment.

```sh
python -m pip install agentmemory-local==0.1.0rc1
agentmemory doctor --mcp
agentmemory setup --client codex
```

Run the last two commands inside your Git worktree. Restart the client and approve the project server if prompted. Ask it to record a decision, save a checkpoint and return the checkpoint ID. Supply that ID to resume in a fresh session.

```sh
agentmemory dashboard
agentmemory health --json
```

Keep the loopback dashboard link private. The database and backups are plaintext. Retrieved content can be sent to the model configured in your agent. Optional semantic search uses a separate model download. No paid embedding service is required.

[Installation](https://github.com/emirhannavdar/AgentMemory/blob/main/docs/agent-setup.md) | [Host validation](https://github.com/emirhannavdar/AgentMemory#supported-agents) | [Security](https://github.com/emirhannavdar/AgentMemory/blob/main/SECURITY.md) | [Issues](https://github.com/emirhannavdar/AgentMemory/issues)
