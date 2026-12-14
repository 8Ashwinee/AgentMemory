# Guarded decision updates

When several callers can edit the same decision, read its current revision before editing. Use `--expected-revision` to require that revision on the write.

```powershell
uv run agentmemory get --id 1 --show-revision
uv run agentmemory update --id 1 --expected-revision 1 --title "Use SQLite FTS5" --body "Index current decisions."
```

The first command prints the revision with the decision. New decisions and older decisions with no revision history start at revision 1. A successful update saves the previous contents under that revision and advances the current revision.

If another caller has already updated the decision, the guarded write exits with status 1 and reports the expected and current revisions. Read the current decision and reconcile your edit before retrying. A rejected edit leaves the decision, its history and the search index intact. Project and archive checks still apply.

Existing scripts can continue to call `update` without `--expected-revision`. Those writes preserve history and apply without comparing the caller's revision.

## Archive and reactivate a decision

Use `archive` to remove a decision from active results while retaining its history. Search archived decisions with `--archived` and use `unarchive` to make a decision active again.

```powershell
uv run agentmemory archive --id 1
uv run agentmemory search --archived --query "SQLite"
uv run agentmemory unarchive --id 1
```

Reactivating a decision preserves its ID, revision history and evidence. The usual Git and file evidence checks apply when the active decision is retrieved again. Repeating `unarchive` on an active decision succeeds without changing the record.

## Permanently delete a decision

Use `purge` for permanent deletion from the selected database. Pass the exact decision ID and confirm with `--yes`.

```powershell
uv run agentmemory purge --id 1 --yes
```

The command uses the current Git project. For a decision stored under a manual project name, pass its original `--project` and `--db` options.

Purge removes the decision, its revision history, evidence, archive marker and search entry in one transaction. Checkpoint notes are independent records. A checkpoint that linked to the deleted decision reports its ID as unavailable on resume. Subsequent decisions use new IDs, so a stale link cannot point to a replacement decision.

Purge removes records from the active SQLite database. Backup copies and storage remnants may still contain previous data.
