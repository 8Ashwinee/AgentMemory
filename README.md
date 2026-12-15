
# AgentMemory

**Your agent changes. Your context shouldn't.**

Local-first, persistent, and shared project memory for AI coding agents.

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

Review any setup approvals and start a fresh session after registration. Ask Codex to save a decision and a checkpoint with the next step. In another session, ask it to resume the project from AgentMemory. [Setup guide and Claude Code instructions](docs/agent-setup.md)

## Open the local dashboard

Run this in your Git worktree with AgentMemory installed:

```sh
agentmemory dashboard
```

From an AgentMemory source checkout, use `uv run agentmemory dashboard`. The browser opens a private loopback link. Keep that link private and press Ctrl+C in the terminal to stop the server. Use `--no-open` to print the link, or `--db PATH --project NAME` to open an existing named project.

Search decisions, inspect their revisions and source evidence, browse session checkpoints and compare conflicting decisions. You can add, archive and restore decisions. Refresh to load changes made by your agents. The dashboard reads the selected project's records into the browser and filters them locally.

Open an active decision and select **Edit decision** to change its title or text. **Save changes** preserves the previous version in history and keeps the Git evidence and conflict key/value. If another writer updated the record, copy your draft, refresh and reopen it before retrying.

In **Conflicts**, open a decision and compare the alternatives for its key. Confirm **Keep** to archive the listed alternatives together. This preserves their revisions and keeps decisions that agree with the selected value. Restore an alternative from **Archive** to undo its removal.

Open **Storage & backups** below the record list to see per-project record counts and payload sizes. Choose **Create project backup** for a local SQLite snapshot. **Restore copy** creates a new database and shows its path. Open it with `agentmemory dashboard --db "<restored path>"` in the same worktree, adding the same `--project` for named projects. [Backup and restore guide](docs/database-backup.md)

### Review old decisions

Open **Archive suggestions** below the record list to review decisions at least 90 days old, oldest first. Select a decision to inspect its history before archiving it. Restore it from **Archive** to make it active again.

Age starts at creation and resets on an edit, an exact duplicate save or a restore. Reads and searches leave it unchanged. Decisions with an unknown age, a decision key, Git evidence (including earlier revisions) or any checkpoint reference stay protected. Pre-upgrade decisions remain undated until the next qualifying write.

Run `agentmemory cleanup --days 90` for a read-only preview. Add `--apply` to recheck eligibility under a write lock and archive the current matches together. This never permanently deletes records. Both commands support `--db` and `--project`.

For automatic archiving on a single dashboard launch, run `agentmemory dashboard --auto-archive-days 180`. The setting applies once at startup for that project. Normal launches do no cleanup. The review list always uses 90 days.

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

For an unfamiliar message, open **Errors → Find similar** or pass `--similar`. This compares error messages by word overlap, ignoring common variable details such as line numbers, process IDs, ports and long hex addresses. Remaining numeric codes must agree. A score measures shared words, not the likelihood that the fix works. Opening a saved error also shows related solutions.

Open an active decision for up to five similar records. The score uses distinct words in the title and body, with case and Unicode normalization. Suggestions require two shared words and at least 70% Sørensen–Dice overlap. You decide whether to archive a record.

The dashboard's **Priority** order uses references in the last 20 project checkpoints. A reference earns 20 points in the latest checkpoint down to one in the oldest. Lexical, semantic and hybrid search give matching decisions a boost of up to three rank positions. Archived searches retain their original order.

## Export project decisions

In the dashboard, open **Decisions → Export** and choose Markdown or JSONL. The download includes eligible decisions from the entire project, even when a search filter is active. The dialog reports how many records were skipped. Custom templates are available from the CLI.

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

Run `agentmemory export --plugin index.toml --output index.txt`. Each record supplies `$id`, `$title` and `$body`. Use `$$` for a literal dollar sign. The renderer adds a newline after each record. Templates use UTF-8 TOML up to 16 KiB and are loaded only by explicit path. The output is a plaintext snapshot. Use [database backup](docs/database-backup.md) to preserve full history and checkpoints.

## Use Cursor

From the target Git worktree with AgentMemory installed, run `agentmemory setup --client cursor`. Reload the workspace and enable the AgentMemory server if prompted. Ask Cursor to call `memory_search` for a known project decision. [Setup guide](docs/agent-setup.md)

## See a handoff

![Codex saves a SQLite decision, recovers it in a fresh session, flags changed evidence and keeps an independent clone isolated.](docs/assets/codex-handoff.gif)

This animation illustrates a synthetic project using direct MCP calls through Codex App Server. [Watch the MP4](docs/assets/codex-handoff.mp4) · [Run the demo locally](docs/preview-release.md#verify-handoff-without-model-usage)

## Overview

AI coding agents are changing the way developers build software.

However, they still face a fundamental problem: **context does not reliably survive across sessions, tools, and providers.**

Every time you start a new session or switch between coding agents, you may need to explain your project architecture, previous decisions, coding conventions, known issues, and development progress all over again.

AgentMemory aims to solve this problem.

It is an open-source, local-first memory layer designed to give AI coding agents persistent, structured, and shared project knowledge without requiring cloud infrastructure or paid APIs.

**One project. One memory. Multiple agents.**

## The Problem

Modern AI coding workflows introduce several challenges:

- Context is lost between sessions.
- Different agents maintain separate memory systems.
- Developers repeatedly explain the same project details.
- Architectural decisions are forgotten.
- Previously resolved errors may be repeated.
- Large context windows increase token consumption.
- Project knowledge becomes fragmented across conversations.
- Cloud-based memory solutions can introduce privacy concerns and vendor lock-in.

AgentMemory aims to provide a unified memory layer that addresses these challenges.

## Vision

Build a universal, provider-independent memory layer for AI-assisted software development.

A developer should be able to:

1. Start working on a project with Claude Code.
2. Save important architectural decisions and development progress.
3. Continue the same project with Codex.
4. Switch to Cursor or another compatible coding agent.
5. Retrieve relevant project knowledge without rebuilding the entire context.

The memory should belong to the project and its developer, not to a specific AI provider.

## How It Works

The following diagram represents the proposed architecture.

```mermaid
flowchart TD
    A[Claude Code] --> M[MCP / Integration Layer]
    B[Codex] --> M
    C[Cursor] --> M
    D[Other AI Agents] --> M

    M --> E[AgentMemory Core]
    F[CLI] --> E

    E --> G[Project Isolation]
    E --> H[Memory Management]
    E --> I[Search and Retrieval]
    E --> J[Context Optimization]

    G --> K[(Local SQLite Database)]
    H --> K
    I --> K
    J --> K
```

AgentMemory is designed to run locally on the developer's machine.

Compatible agents will interact with a shared memory core through the Model Context Protocol (MCP) or dedicated integrations.

Project knowledge will be stored in a local SQLite database and retrieved when relevant to the current task.

No mandatory cloud service. No mandatory paid API. No provider lock-in.

## Feature Scope

| Feature | Description |
|---|---|
| Persistent Memory | Preserve project knowledge across sessions. |
| Cross-Agent Memory | Share knowledge between compatible coding agents. |
| Project Isolation | Keep memory separated across different projects. |
| Full-Text Search | Retrieve relevant information using SQLite FTS5. |
| Semantic Search | Find relevant memories based on meaning. |
| Context Compression | Reduce unnecessary context and token consumption. |
| Decision Tracking | Record architectural and technical decisions. |
| Error Memory | Preserve known errors and their verified solutions. |
| Session Resume | Restore relevant context from previous sessions. |
| Git Awareness | Associate memories with repository history and changes. |
| Conflict Detection | Identify potentially contradictory or outdated memories. |
| Secret Filtering | Help prevent sensitive information from being stored. |
| Memory Dashboard | Inspect, manage, and organize project memories. |

The roadmap below distinguishes available features from planned work.

## Design Principles

### Local First

Project memory should remain on the developer's machine by default.

### Privacy First

Developers should have control over what is stored, retrieved, exported, and deleted.

### Agent Agnostic

AgentMemory should not depend on a single AI model, provider, or coding tool.

### Zero Mandatory Infrastructure Cost

Core functionality should work without paid APIs, external databases, GPUs, or centralized servers.

### Transparent Memory

Stored knowledge should be inspectable, editable, and removable by the developer.

### Simplicity

Prefer reliable, lightweight solutions over unnecessary dependencies and architectural complexity.

### Extensibility

New agents, search engines, and memory integrations should be supported through modular interfaces.

## What Makes AgentMemory Different?

AgentMemory aims to combine the following capabilities into a single developer-focused memory layer:

- Shared memory across different coding agents.
- Project-aware and Git-aware knowledge.
- Structured architectural decision history.
- Persistent error and solution tracking.
- Detection of conflicting or outdated knowledge.
- Local storage with developer-controlled data.
- Context retrieval designed to reduce unnecessary token usage.

Rather than simply storing conversation history, AgentMemory aims to preserve the knowledge that matters throughout a project's lifecycle.

These are design goals, not claims of unique or completed functionality. Competitive research and technical benchmarks will help validate them.

## Technology Stack

### Core

- Python 3.12+
- SQLite
- SQLite FTS5
- MCP Python SDK
- Pydantic
- Typer
- uv
- Pytest
- ONNX Runtime for optional local semantic search

### Future Extensions

- GitHub Actions for cross-platform checks
- sqlite-vec
- Sentence Transformers
- FastAPI

Additional technologies may be introduced when justified by performance, reliability, or integration requirements.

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
- [ ] Context optimization.
- [x] Exact decision deduplication and similar decision suggestions.
- [x] Project-scoped error and solution recall.
- [x] Dashboard conflict resolution with reversible archiving.
- [x] Decision conflict detection.
- [x] Git and file evidence integration.
- [x] Local retrieval benchmark fixture.
- [ ] Independent and larger retrieval benchmarks.

### Phase 4 — Open Source Release

- [ ] Installation documentation.
- [ ] Usage examples.
- [ ] Demo GIF and video.
- [ ] PyPI distribution.
- [ ] GitHub Releases.
- [x] Contribution guidelines.
- [ ] Automated CI checks.
- [ ] Security review.

### Phase 5 — Ecosystem and Growth

- [x] Cursor workspace MCP registration.
- [ ] Additional agent integrations.
- [x] Local TOML export plugins.
- [x] Local memory dashboard.
- [ ] Token efficiency benchmarks.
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

AgentMemory is preparing a Codex source preview. Wheel and source installs passed CLI and MCP checks on Windows 11, Ubuntu on WSL2 and macOS. The Codex handoff demo ran on Windows. [Detailed project status](docs/PROJECT_STATUS.md)

Install from a source checkout with `uv sync --locked`, then run `uv run agentmemory doctor`. [Installation diagnostics](docs/diagnostics.md) · [MCP setup](docs/MCP.md) · [Search guide](docs/semantic-search.md)

## Security and Privacy

Security and privacy are core architectural requirements.

The project aims to provide:

- Local data storage by default.
- No mandatory external data transmission.
- Project-level memory isolation.
- Sensitive information filtering.
- Explicit memory deletion.
- Developer-controlled memory retrieval.
- Protection against unauthorized memory access.

Secret filtering will be treated as a defense-in-depth mechanism, not a guarantee that sensitive information can never be stored.

Security limitations and the threat model will be documented as the project evolves.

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
