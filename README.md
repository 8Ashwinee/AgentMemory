
# AgentMemory

**Your agent changes. Your context shouldn't.**

Save a decision in one coding session, resume it in another and see when the supporting files change. AgentMemory stores the project history in local SQLite.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Status](https://img.shields.io/badge/Status-Early%20Development-orange)
![Local First](https://img.shields.io/badge/Local--First-Yes-success)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

---

## Start with Codex

Open your Git project in local Codex and send this request:

```text
Install AgentMemory in the current Git project from https://github.com/emirhannavdar/AgentMemory
```

Review any setup approvals and start a fresh session after registration. Ask Codex to save a decision and a checkpoint with the next step and return the checkpoint ID. In another session, ask it to call `session_resume` with that checkpoint ID. [Setup guide and Claude Code instructions](docs/agent-setup.md)

### Release candidate

The package is `agentmemory-local` and the CLI is `agentmemory`. After [the RC appears on PyPI](https://pypi.org/project/agentmemory-local/0.1.0rc1/), install it with `uv tool install agentmemory-local==0.1.0rc1` or `python -m pip install agentmemory-local==0.1.0rc1` in a virtual environment. Run `agentmemory setup --client codex` in your project. Until then, use the checkout instructions below.

## Quick start from source

With Git and uv installed, run these commands in an AgentMemory checkout. The named demo uses its own project scope.

```sh
uv sync --locked --python 3.12
uv run agentmemory doctor --mcp
uv run agentmemory add --project demo --title "Use SQLite" --body "Keep project data local."
uv run agentmemory health --project demo
uv run agentmemory dashboard --project demo
```

## Open the local dashboard

![Local dashboard with synthetic project decisions](docs/assets/dashboard.png)

### Review memory health

Open **Memory health** to inspect conflicts, similar pairs, Git evidence, archive suggestions, backups and database integrity. Select a finding to review its records. From the CLI, use `agentmemory health --json`. [Read the report and benchmark methodology](docs/memory-health.md)

![Health report and conflict review](docs/assets/memory-health.png)

### Extend the dashboard

Open **Plugins** to import and enable a [local TOML rule or template](docs/plugins.md). Try [the evidence check](examples/plugins/require-evidence.toml) to find decisions without source references. Plugins start disabled.

![Installed TOML plugins](docs/assets/plugins.png)

### Start the server

Run this in your Git worktree with AgentMemory installed:

```sh
agentmemory dashboard
```

From an AgentMemory source checkout, use `uv run agentmemory dashboard`. The browser opens a private loopback link. Keep that link private and press Ctrl+C in the terminal to stop the server. Use `--no-open` to print the link, or `--db PATH --project NAME` to open an existing named project.

Search decisions, inspect their revisions and source evidence, browse session checkpoints and compare conflicting decisions. You can add, archive and restore decisions. Refresh to load changes made by your agents. The dashboard reads the selected project's records into the browser and filters them locally.

Open an active decision and select **Edit decision** to change its title or text. **Save changes** preserves the previous version in history and keeps the Git evidence and conflict key/value. If another writer updated the record, copy your draft, refresh and reopen it before retrying.

In **Conflicts**, open a decision and compare the alternatives for its key. Confirm **Keep** to archive the listed alternatives together. This preserves their revisions and keeps decisions that agree with the selected value. Restore an alternative from **Archive** to undo its removal.

Open **Storage & backups** below the record list to see per-project record counts and payload sizes. Choose **Create project backup** for a local SQLite snapshot. **Restore copy** creates a new database and shows its path. Open it with `agentmemory dashboard --db "<restored path>"` in the same worktree, adding the same `--project` for named projects. [Backup and restore guide](docs/database-backup.md)

In **Storage & backups → Automatic backups**, choose Hourly, Daily or Weekly and select **Save schedule**. The dashboard or the MCP server for the same project must be running. The next launch catches up on a missed backup. AgentMemory keeps the latest seven automatic copies separately from manual backups. [Scheduling and retention](docs/database-backup.md#automatic-project-backups)

### Project settings

Open **Project settings** below the record list. **Save preferences** applies the following choices to this database path and project. Linked Git worktrees share preferences. A different clone or restored database path starts with its own defaults.

- **Archiving** sets the review age in days. Automatic archiving is off by default. Enable it to archive eligible decisions at that age on subsequent dashboard launches. Saving preferences never archives records immediately.
- **Dashboard search** matches an exact phrase or all terms in any order. Choose a default sort order for the record list. CLI and MCP retrieval are unchanged.
- **Privacy** keeps search text out of the browser address by default. Enabling it can expose queries in browser history and copied links. Turn off local MCP counters to stop future recording for this Git project. Existing totals remain available. The server environment override `AGENTMEMORY_USAGE=0` takes precedence.

Use **Save schedule** separately to update automatic backups. Both the settings panel and **Storage & backups** manage the same schedule. Preferences live in the local AgentMemory data directory in `preferences.sqlite3` and stay outside memory snapshots.

### Review old decisions

Open **Archive suggestions** below the record list to review eligible decisions, oldest first. The default threshold is 90 days. Select a decision to inspect its history before archiving it. Restore it from **Archive** to make it active again.

Age starts at creation and resets on an edit, an exact duplicate save or a restore. Reads and searches leave it unchanged. Decisions with an unknown age, a decision key, Git evidence (including earlier revisions) or any checkpoint reference stay protected. Pre-upgrade decisions remain undated until the next qualifying write.

Run `agentmemory cleanup --days 90` for a read-only preview. Add `--apply` to recheck eligibility under a write lock and archive the current matches together. This never permanently deletes records. Both commands support `--db` and `--project`.

For a single launch, run `agentmemory dashboard --auto-archive-days 180`. This overrides the saved startup policy once. The review list continues to use the saved threshold. The standalone cleanup command keeps its own 90-day default.

## Track MCP usage

Restart the AgentMemory MCP server after upgrading. Run `agentmemory dashboard` in the same Git worktree with the same database and open **Usage**. Choose today or the last 7, 30 or 90 UTC days. **Download CSV** exports the selected period by day and tool.

The report counts successful MCP calls and compares response text before and after context budgeting. Token estimates use four UTF-8 bytes per token. Actual tokenization and provider billing vary. Reporting starts with new calls. Set `AGENTMEMORY_USAGE=0` in the MCP server environment to disable collection. [Measurement and privacy details](docs/MCP.md#usage-reports)

## Recall errors and related decisions

Open **Errors** in the dashboard to save an error and the solution that worked, or use the CLI:

```sh
agentmemory error-add --error "Database is locked" --solution "Close the second writer"
agentmemory error-search --query "locked"
agentmemory error-search --similar --query "SQLite busy at line 105"
agentmemory similar --id 1
```

Error memory is explicit and project-scoped. Repeating the same pair reuses its ID. Search checks all supplied words against the error and solution. Agents can use `error_store` and `error_search` over MCP.

Open an entry in **Errors** and choose **Edit error** or **Delete error**. If another session changed the entry, refresh and review the latest version first. Edits keep the ID and replace the previous text without revision history. Deletion requires confirmation and permanently removes the pair from the current database. Existing backups remain unchanged.

Use the ID returned by `error-search` to update either field or both. Only run the final command if you intend to delete the entry.

```sh
agentmemory error-update --id 1 --solution "Commit the open transaction before retrying"
agentmemory error-update --id 1 --error "SQLite database is locked"
agentmemory error-delete --id 1 --yes
```

For an unfamiliar message, open **Errors → Find similar** or pass `--similar`. This compares error messages by word overlap, ignoring common variable details such as line numbers, process IDs, ports and long hex addresses. Remaining numeric codes must agree. A score measures shared words, not the likelihood that the fix works. Opening a saved error also shows related solutions.

Open an active decision for up to five similar records. The score uses distinct words in the title and body, with case and Unicode normalization. Suggestions require two shared words and at least 70% Sørensen–Dice overlap. You decide whether to archive a record.

The dashboard's **Priority** order uses references in the last 20 project checkpoints. A reference earns 20 points in the latest checkpoint down to one in the oldest. Lexical, semantic and hybrid search give matching decisions a boost of up to three rank positions. Archived searches retain their original order.

## Export project decisions

In the dashboard, open **Decisions → Export** and choose Markdown or JSONL. The download includes eligible decisions from the entire project, even when a search filter is active. The dialog reports how many records were skipped. Enabled templates are available in the same dialog.

Run in a Git worktree, or pass `--project NAME` for a named project. Choose a new output path. The default format is Markdown.

```sh
agentmemory export --output decisions.md
agentmemory export --format jsonl --output decisions.jsonl
```

Only active decisions that pass the evidence and conflict checks are exported. The command reports how many need review. It creates no file when there are no eligible decisions. If a credential pattern is detected in a selected record, the entire export stops.

### Local export plugins

For a compact decision index, save this as `index.toml`:

```toml
version = 1
template = "[$id] $title"
```

Run `agentmemory export --plugin index.toml --output index.txt`. Each record supplies `$id`, `$title` and `$body`. Use `$$` for a literal dollar sign. The renderer adds a newline after each record. Version 1 templates use UTF-8 TOML up to 16 KiB and require an explicit path. The output is a plaintext snapshot. Use [database backup](docs/database-backup.md) to preserve full history and checkpoints.

## Use Cursor

From the target Git worktree with AgentMemory installed, run `agentmemory setup --client cursor`. Reload the workspace and enable the AgentMemory server if prompted. Ask Cursor to call `memory_search` for a known project decision. [Setup guide](docs/agent-setup.md)

## See a handoff

![Codex saves a SQLite decision, recovers it in a fresh session, flags changed evidence and keeps an independent clone isolated.](docs/assets/codex-handoff.gif)

This animation illustrates a synthetic project using direct MCP calls through Codex App Server. [Watch the MP4](docs/assets/codex-handoff.mp4) · [Run the demo locally](docs/preview-release.md#verify-handoff-without-model-usage)

## How it works

A project-bound MCP stdio server and the CLI use the same local SQLite store. Agents save decisions and checkpoints explicitly. Linked worktrees share a project identity. Independent clones start with separate memory. File hashes and Git history help identify stale evidence before a handoff.

The default search engine uses SQLite FTS5. Optional [semantic and hybrid search](docs/semantic-search.md) runs locally on CPU. No paid embedding API or central service is required. AgentMemory uses Python 3.12+, Typer, Pydantic and the MCP Python SDK.

## Roadmap

### Phase 0 — Research and Design

- [x] Analyze existing AI memory solutions.
- [x] Identify limitations and opportunities.
- [ ] Validate project differentiation.
- [x] Review MCP and Agent Skills standards.
- [ ] Validate project and package naming.
- [x] Define the initial architecture.
- [x] Document proposed architectural decisions.

### Phase 1 — Memory Core

- [x] SQLite database schema.
- [x] Decision CRUD, revision history, archiving, backup and restore.
- [x] Project isolation.
- [x] SQLite FTS5 search.
- [x] Command-line interface and diagnostics.
- [x] Core and integration tests on Windows.
- [ ] Linux and macOS verification.

### Phase 2 — Agent Integration

- [x] MCP stdio server.
- [ ] Authenticated Claude Code handoff.
- [x] Live Codex handoff on Windows.
- [x] Session persistence and restoration.
- [x] Shared memory across Codex and the MCP SDK test client.
- [ ] Validate handoff across additional coding agents.

### Phase 3 — Intelligent Memory

- [x] Local semantic and hybrid search with a SQLite vector cache.
- [x] Automatic checkpoint-based prioritization.
- [x] Context optimization.
- [x] Exact decision deduplication and similar decision suggestions.
- [x] Project-scoped error and solution recall.
- [x] Dashboard conflict resolution with reversible archiving.
- [x] Decision conflict detection.
- [x] Git and file evidence integration.
- [x] Local retrieval benchmark fixture.
- [ ] Independent and larger retrieval benchmarks.

### Phase 4 — Open Source Release

- [x] Installation documentation.
- [x] Usage examples.
- [x] Demo GIF and video.
- [ ] PyPI distribution.
- [ ] GitHub Releases.
- [x] Contribution guidelines.
- [x] Automated CI checks.
- [ ] Security review.

### Phase 5 — Ecosystem and Growth

- [x] Cursor workspace MCP registration.
- [ ] Additional agent integrations.
- [x] Local TOML export plugins and health rules.
- [x] Read-only CLI and dashboard health reports.
- [x] Local memory dashboard.
- [x] Token efficiency benchmarks.
- [ ] Community-driven development.

## Supported Agents

| Agent | Integration | Status |
|---|---|---|
| Claude Code | MCP | Connection checked. Authenticated handoff pending. |
| OpenAI Codex | MCP | Live read, write and resume verified on Windows |
| Cursor | MCP | Workspace registration and stdio tested on Windows. Live editor handoff pending. |
| Other MCP-compatible agents | MCP | Planned |

AgentMemory is designed to remain independent of any individual AI provider.

## Project Status

The Codex preview candidate is local. Earlier package checks covered Windows, Ubuntu on WSL2 and macOS. See the [candidate checklist](docs/preview-release.md) for current evidence and outstanding checks. [Detailed project status](docs/PROJECT_STATUS.md)

Install from a source checkout with `uv sync --locked`, then run `uv run agentmemory doctor`. [Installation diagnostics](docs/diagnostics.md) · [MCP setup](docs/MCP.md) · [Search guide](docs/semantic-search.md)

## Security and Privacy

Keep local databases, plaintext exports, backups and dashboard links private. Agents may send retrieved content to a model provider. Secret filtering is best effort. See the [security policy](SECURITY.md) for trust boundaries and private reporting.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for local setup, tests and bug reports. The [removal guide](docs/uninstall.md) covers MCP registration and local data.

Contributions are welcome, including:

- Architecture proposals.
- Research and competitive analysis.
- Feature suggestions.
- Bug reports.
- Agent integrations.
- Documentation improvements.
- Security reviews.
- Performance optimizations.
- Testing and benchmarks.

If you are interested in contributing, feel free to open an issue to discuss your ideas before starting a major implementation.

## Support the Project

If you believe AI coding agents should have persistent, portable, and developer-owned memory:

- Star this repository.
- Share the project with other developers.
- Suggest features or improvements.
- Join the development effort.

Every contribution helps shape the future of AgentMemory.

## License

AgentMemory is intended to be released under the MIT License.

See the [LICENSE](LICENSE) file for details.

---

**AgentMemory — One project. One memory. Multiple agents.**

Built for developers. Designed for AI agents. Owned by you.
