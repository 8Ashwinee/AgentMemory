# Review a change before editing

RC4 adds two read-only MCP tools and local review controls. In a Git worktree, run `agentmemory git scan --dry-run` and review the intended scope. Then run `agentmemory git scan --limit 200`. For an existing RC3 scan use `agentmemory git refresh` to rebuild the cache under the same settings. A new scan format resets the previous comparison baseline. Run another scan after a commit to compare again.

## A catalog migration

A teammate moved the catalog module twice. The old manifest cited by a decision changed. Before editing, open **Git Intelligence → Pre-change Review**, enter a path, press Enter to add it, and choose **Review changes**. Repeat for up to 20 repo-relative file arguments. An absent path may still have history or a containing workspace. A missing result is never a guarantee of safety.

![Catalog migration with a related test, a stale decision and a previous failure](assets/rc4-preflight.png)

For this example project the equivalent commands are

```sh
agentmemory git preflight --file services/catalog.py --file pyproject.toml --json
agentmemory git impact --file services/catalog.py --depth 2
agentmemory git hotspots
agentmemory git cochange --file services/catalog.py
agentmemory git onboarding
agentmemory git onboarding --package packages/catalog
```

Choose **Overview → Start onboarding** to copy a project or package report. The dashboard fits this report to 8,192 bytes. Inspect the omitted count. CLI reports are unbudgeted. Use `--db` after each subcommand for a custom database.

### Reading the evidence

- A confirmed decision is a saved project record. A changed file, a conflict, a pending link or unverifiable history can require review. A flagged decision withholds its prior advice. Check the original and its revisions locally.
- Observed events cite Git evidence. A commit subject can be wrong or malicious. The reason for a change remains unknown unless there is evidence.
- Inferred relationships include possible imports, name matches, co-changes and exact inverse candidates. Direct and second-level traversal use reverse import and package edges. Test matches use imports, co-change or naming hints. No test is executed by these reports.
- Explicit reverts and possible inverses are separate. The latter compare complete path, mode and blob transitions within a linear scan segment. Merges break the chain. Excluded, truncated, binary and partial inversions cannot establish a match. A dependency returning after removal in scan order is a possible reintroduction.
- **Hotspots** counts edits and conventional `fix` commits, including line churn. Co-change uses the [existing window limits](git-history-intelligence.md). Frequency says nothing about defect severity.

![Hotspots showing commit frequency and lines added or removed](assets/rc4-hotspots.png)

## Manage explicit links

Open **Git Intelligence → Decisions → Manage evidence**. Choose the link type, review its IDs and select **Add or reconfirm** or **Remove link**. The original Git finding review dialog can also promote a candidate or link it to an active decision. Use your own IDs and a reachable commit hash of at least seven characters in these examples.

```sh
agentmemory git decisions --file services/catalog.py
agentmemory git decisions --decision-id 14
agentmemory git decisions --commit 87a788a
agentmemory git evidence add --decision-id 14 --commit 87a788a
agentmemory git evidence add --decision-id 14 --error-id 8
agentmemory git evidence add --error-id 8 --file services/catalog.py
agentmemory git evidence remove --decision-id 14 --error-id 8
```

![Decision evidence with the paths and revisions that need review](assets/rc4-decisions.png)

The current decision can link to several commits and errors. Editing it freezes the old links under the prior revision and marks carried links for review. Reconfirm each relevant link or remove it. A full hash can remove an unreachable commit. Direct file evidence takes precedence over other files in a linked commit. A commit-only link maps to paths visible in the saved window. Editing a decision does not rerun any tests.

Archiving hides decisions from active reports. Purging a decision or deleting an error removes its corresponding links. Clearing discovery leaves these explicit links intact and removes the derived scan and its finding reviews. Keep a full [database backup](database-backup.md) before upgrading. A backup contains plaintext project data.

## Limits

Use the same project, worktree and database as the scan. Named projects have no Git context. A stale scan needs a local refresh. Review scope, gaps and omission counts before acting. Scans use committed HEAD history, with working files checked separately for evidence freshness. Shallow or restricted scans can miss earlier changes. The agent may send retrieved material to its provider. Avoid confidential data in all saved records.
