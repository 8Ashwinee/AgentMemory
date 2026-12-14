# Review conflicting decisions

Give decisions about the same setting a shared key and a short comparable value.

```powershell
uv run agentmemory add --title "Use SQLite" --body "Keep project data local." --key database.engine --value sqlite
uv run agentmemory add --title "Use PostgreSQL" --body "Use a database service." --key database.engine --value postgres
uv run agentmemory conflicts --key database.engine
```

`conflicts` lists the competing values and decision IDs. Omit `--key` to review all conflicts in the project. Keys are case-insensitive and use up to 64 ASCII letters, digits, dots, underscores or hyphens. Values use up to 128 characters after case folding and whitespace normalization. Use the same value spelling for equivalent choices.

Two current decisions conflict when they have the same project and key, different normalized values, and both pass the current worktree's evidence checks. Decisions without evidence are eligible throughout the project. Archived decisions and historical revisions are excluded. Decisions saved without keys remain readable and searchable. Free-text titles and bodies are outside the comparison.

CLI search flags matching conflicts and withholds their titles and bodies. Use CLI `get` for direct inspection of a decision and its review warning. MCP `memory_get`, `memory_search`, and `session_resume` return affected decisions with `needs_review`, the competing ID, and no title or body. An alternative can trigger review even if it does not match the search text.

To resolve a conflict, archive the obsolete decision or update its value after reviewing the rationale. Use `--expected-revision` to guard the edit. An update with both `--key` and `--value` can classify a previously unkeyed decision. Once assigned, the key stays with that decision and the previous values remain in `history`.
