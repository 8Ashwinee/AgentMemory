
# AgentMemory

**Your agent changes. Your context shouldn't.**

Local-first, persistent, and shared project memory for AI coding agents.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Status](https://img.shields.io/badge/Status-Early%20Development-orange)
![Local First](https://img.shields.io/badge/Local--First-Yes-success)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

---

## Start with Codex or Claude Code

Open your target Git project in the local coding agent and ask it to install AgentMemory from this repository. The agent can install the locked environment, configure MCP for your worktree, and verify startup. [Agent setup guide](docs/agent-setup.md)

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
- Local web dashboard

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
- [ ] Memory prioritization.
- [ ] Context optimization.
- [ ] Memory deduplication.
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

- [ ] Cursor integration.
- [ ] Additional agent integrations.
- [ ] Plugin system.
- [ ] Local memory dashboard.
- [ ] Token efficiency benchmarks.
- [ ] Community-driven development.

## Supported Agents

| Agent | Integration | Status |
|---|---|---|
| Claude Code | MCP | Connection checked. Authenticated handoff pending. |
| OpenAI Codex | MCP | Live read, write and resume verified on Windows |
| Cursor | MCP | Planned |
| Other MCP-compatible agents | MCP | Planned |

AgentMemory is designed to remain independent of any individual AI provider.

## Project Status

AgentMemory has a working local CLI and MCP stdio server. The SQLite core, worktree isolation, decision evidence, checkpoints, and optional semantic and hybrid search have been exercised on Windows. The project is preparing for a first public release, with cross-platform checks and additional host validation pending. [Detailed project status](docs/PROJECT_STATUS.md)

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
