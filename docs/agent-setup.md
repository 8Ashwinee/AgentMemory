# Install AgentMemory through your coding agent

Open the Git project where you want to use AgentMemory in local Codex, Claude Code or Cursor. Ask the agent to install it from the repository. The agent can clone the source, install the locked environment, configure the target worktree and run the local diagnostics. Reload the project session and approve the local server if the client asks.

```text
Install AgentMemory in the current Git project from https://github.com/emirhannavdar/AgentMemory
```

## Instructions for the coding agent

When saving a handoff, return the checkpoint ID and session ID to the user. In the next session pass exactly one ID to `session_resume`. A request for the latest checkpoint needs the session ID.

For the package installation route after the RC is available on PyPI, run `uv tool install agentmemory-local==0.1.0rc1`, then `agentmemory setup --client codex` in the target worktree. Keep that tool environment installed. The repository route below also works before publication.

1. Record the user's current Git worktree as the target before changing directories. The AgentMemory repository is the installation source. Ask for the target only when the current workspace has none or the intended project is unclear.
2. Clone the supplied AgentMemory repository into a persistent directory under the user's home outside the target project. Reuse an existing AgentMemory checkout with the setup command when available. Preserve local edits and use the existing checkout's version if the user asks to keep it.
3. Use the local `uv` executable. If it is missing, install it for the current user using the platform instructions, then use its full executable path if the shell has not picked up the new PATH. Git and local command execution are prerequisites. [uv installation](https://docs.astral.sh/uv/getting-started/installation/)
4. Run the command below with the absolute paths to the installation checkout and the target worktree. Set the client value to `codex`, `claude` or `cursor` according to the user's local session.

   ```text
   uv run --locked --no-dev --python 3.12 --project "<installation checkout>" agentmemory setup --client <client> --worktree "<target worktree>"
   ```

   To upgrade an earlier setup, rerun the same command with the original interpreter, worktree and database options. Setup adds Python isolated mode (`-I`) to matching generated module commands. It reports a conflict for different bindings or ambiguous edits. Review custom launchers separately. Reload the client session after upgrading.

   The command uses the pinned project dependencies, runs the same checks as `doctor --mcp`, registers the local stdio command and checks that the configuration was saved. When the user explicitly requests local semantic or hybrid search, add `--extra semantic` before `agentmemory` and `--semantic` after `setup` to download and verify the optional model.

5. Report the target worktree, the configured client and the diagnostic result. Ask the user to reload the project session and approve the server if prompted. When the tools are visible in the reloaded session, use `memory_search` to verify access without creating a test decision.

### Codex sandbox approval

Codex's default workspace policy protects `.codex` and Git's metadata. If `setup` reports that access was denied, request approval for the same project-scoped setup command through Codex's command approval flow. On supported clients, **Approve for me** can review that command automatically. After setup succeeds, run `agentmemory doctor --mcp` from the target worktree to verify the server. Keep existing trust and session-wide permissions in place. [Codex protected paths](https://learn.chatgpt.com/docs/agent-approvals-security#protected-paths-in-writable-roots) · [Codex automatic review](https://learn.chatgpt.com/docs/sandboxing/auto-review)

## What setup changes

Codex uses the worktree's `.codex/config.toml`. Claude Code uses its `.mcp.json`. Cursor uses `.cursor/mcp.json` with an `mcpServers.agentmemory` entry. Setup adds only the AgentMemory entry, preserves other settings, and excludes the local file through Git's local ignore rules. Identical registrations can be checked again with the same command. If the file is tracked or an incompatible AgentMemory registration already exists, setup preserves it and reports the conflict. Client trust settings stay under the user's control. [Codex project MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli#configure-with-configtoml) · [Claude Code project scope](https://code.claude.com/docs/en/mcp#project-scope)

Run setup for each client in the same target worktree to use its shared local memory. First-time installation needs network access to fetch the source, Python and dependencies when they are absent. The running MCP server and SQLite database stay local. The first successful memory write creates the database if necessary. [Installation diagnostics](diagnostics.md) · [MCP tools and manual setup](MCP.md)
