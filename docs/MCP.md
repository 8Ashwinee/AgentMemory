# MCP stdio server

AgentMemory exposes decision storage, retrieval and search through the official Python MCP SDK. The host launches one local process bound to a Git worktree. Tool calls use the same SQLite database and Git project identity as the CLI.

## Start the server

From the AgentMemory source checkout, install the locked environment:

```powershell
uv sync --locked
```

Configure your MCP client's local stdio server with the installed executable and the absolute path to the Git worktree whose memory you want to use. For clients that use an `mcpServers` JSON object:

```json
{
  "mcpServers": {
    "agentmemory": {
      "command": "C:/path/to/AgentMemory/.venv/Scripts/agentmemory-mcp.exe",
      "args": ["--worktree", "C:/path/to/project"]
    }
  }
}
```

On Linux or macOS the executable is `.venv/bin/agentmemory-mcp`. To use a particular existing database, add `"--db", "<absolute SQLite path>"` to the argument list or set `AGENTMEMORY_DB` in the host configuration. The default database is the same user-local file used by the CLI. If you used a named `--project` with the CLI, those records stay in their named scope. The MCP server uses the automatic Git scope.

## Tool arguments

Each call takes one `request` object.

| Tool | Example arguments | Results |
| --- | --- | --- |
| `memory_store` | `{"request":{"title":"Use SQLite","body":"Keep data local.","evidence_paths":["pyproject.toml"]}}` | Returns the new decision ID. Evidence paths are optional and relative to the bound directory. |
| `memory_get` | `{"request":{"decision_id":1}}` | Returns an active decision or review metadata. IDs outside the project receive the same response as missing IDs. |
| `memory_search` | `{"request":{"query":"SQLite local","limit":5}}` | Returns ranked decisions and bounded excerpts. The default limit is five and the maximum is ten. |

Read tools open SQLite in read-only mode. The first successful store registers the Git project and creates the database if needed. Linked Git worktrees share records. An independent clone uses a separate identity even when its origin URL matches. A decision with stale or unavailable evidence is returned with `needs_review` and reasons. Its title and body are withheld from tool results. For explicit inspection, use the normal CLI.

The test suite launches an actual stdio subprocess using the official SDK client and exercises both discovery-based and legacy initialization. Claude Code and Codex still need live host verification.
