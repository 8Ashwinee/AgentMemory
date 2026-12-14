# Guarded decision updates

When several callers can edit the same decision, read its current revision before editing. Use `--expected-revision` to require that revision on the write.

```powershell
uv run agentmemory get --id 1 --show-revision
uv run agentmemory update --id 1 --expected-revision 1 --title "Use SQLite FTS5" --body "Index current decisions."
```

The first command prints the revision with the decision. New decisions and older decisions with no revision history start at revision 1. A successful update saves the previous contents under that revision and advances the current revision.

If another caller has already updated the decision, the guarded write exits with status 1 and reports the expected and current revisions. Read the current decision and reconcile your edit before retrying. A rejected edit leaves the decision, its history and the search index intact. Project and archive checks still apply.

Existing scripts can continue to call `update` without `--expected-revision`. Those writes preserve history and apply without comparing the caller's revision.
