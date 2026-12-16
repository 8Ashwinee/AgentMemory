# AgentMemory

Did the team remove Redis, or did someone forget to add it? Give your coding agent evidence from the repository before its first session. AgentMemory can trace dependency changes to commits, show which files changed together and keep reviewed decisions in local SQLite.

Linked worktrees share saved memory. Each worktree has its own Git scan. Independent clones have separate identities. A new agent session can resume from a checkpoint ID.

## Install AgentMemory

Use Python 3.12 or newer, Git and a persistent virtual environment.

```sh
python -m pip install agentmemory-local==0.1.0
agentmemory doctor --mcp
```

Run the diagnostic and the following commands in the Git worktree you want to inspect.

## Try Git Intelligence

```sh
agentmemory git scan --dry-run
agentmemory git scan --limit 200
agentmemory git findings --kind dependency
agentmemory git packages
agentmemory git onboarding
agentmemory git preflight --file pyproject.toml
agentmemory dashboard
```

The scan stores observations from committed code locally. The default window can miss older changes. A dependency change tells you what changed. Review the commit before recording why. To preview new staged files and tracked edits without updating saved findings, run `agentmemory git scan --uncommitted`.

## Connect an agent

Run `agentmemory setup --client codex` in the target worktree. Restart Codex and approve the project server if prompted. The local MCP server exposes twelve tools, including five read-only Git tools. Try asking your agent to do the following.

> Check the saved Git findings for Redis. Cite the commit and manifest if available. If there is no evidence, say so. Do not save a decision.

To revisit a decision later, ask the agent to save a checkpoint and return its ID. Supply that ID in a fresh session. Ask for changes since the checkpoint or run `agentmemory session changes --checkpoint-id CHECKPOINT_ID`. After another commit, repeat the same scan and run `agentmemory git compare`.

```sh
agentmemory health --json
```

Keep the loopback dashboard link private. The database and backups are plaintext. Retrieved content can be sent to the model configured in your agent. Optional semantic search uses a separate model download. No paid embedding service is required.

[Git Intelligence](https://github.com/emirhannavdar/AgentMemory/blob/main/docs/git-history-intelligence.md) | [Installation](https://github.com/emirhannavdar/AgentMemory/blob/main/docs/agent-setup.md) | [Host validation](https://github.com/emirhannavdar/AgentMemory#supported-agents) | [Security](https://github.com/emirhannavdar/AgentMemory/blob/main/SECURITY.md) | [Issues](https://github.com/emirhannavdar/AgentMemory/issues)

<!-- mcp-name: io.github.emirhannavdar/agentmemory -->
