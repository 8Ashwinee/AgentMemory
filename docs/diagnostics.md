# Check a local AgentMemory installation

Run the diagnostics from the checkout where you use AgentMemory.

```powershell
uv run --offline agentmemory doctor
uv run --offline --extra semantic agentmemory doctor --semantic --mcp
```

The default checks run a real FTS5 query in memory, inspect the selected SQLite database and check whether Git can resolve the current worktree. Use `--db` or `AGENTMEMORY_DB` to select another database. A missing database is normal before the first write. An older readable database without an FTS5 index produces a warning. Running CLI search can build the index when needed.

Use `--semantic` to verify the installed model files and run a short CPU inference. Set up the optional dependencies and model files first using the [local search guide](semantic-search.md). Use `--mcp` to launch the server in the current worktree, complete a local stdio handshake and verify the ten required tools in the development checkout. The probe checks the local server independently of any coding-agent account.

On Windows the probe uses standard subprocess pipes and the MCP `2025-11-25` handshake. This keeps the check available in Windows sandboxes that restrict the pipe creation used by asyncio.

Diagnostic runs do not download the model, create a database, migrate its schema or write decisions. A failed required check produces exit status 1. Informational messages and Git warnings leave the exit status at 0. Git is required when `--mcp` is selected.
