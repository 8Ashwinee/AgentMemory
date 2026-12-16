# AgentMemory documentation

Codex preview guides and research. Architectural proposals describe the original design process.

[Pre-change reviews](preflight.md) · [Git Architecture](git-architecture.md) · [Evidence benchmark](preflight-benchmark.md) · [RC4 checklist](rc4-checklist.md)

## Project management

- [Dashboard and CLI guide](dashboard.md)
- [Git History Intelligence](git-history-intelligence.md) · [Hands-on Redis example](redis-walkthrough.md)
- [Launch copy and project artwork](launch.md)
- [Open-source growth audit and 30-day strategy (2026-12)](growth-strategy-2026-12.md)

- [Memory health](memory-health.md)
- [TOML plugins](plugins.md)

- [Project status](PROJECT_STATUS.md)
- [MCP stdio setup and tools](MCP.md)
- [Install through Codex or Claude Code](agent-setup.md)
- [Local installation diagnostics](diagnostics.md)
- [CI and clean installation checks](ci.md)
- [Remove AgentMemory from a project](uninstall.md)
- [Release evidence and host checks](preview-release.md)
- [Release validation and Trusted Publishing](publishing.md)
- [Decision revisions, archiving and deletion](decision-revisions.md)
- [Decision conflict review](decision-conflicts.md)
- [Local semantic and hybrid search](semantic-search.md)
- [SQLite backup and restore](database-backup.md)
- [Roadmap](ROADMAP.md)
- [MVP scope](MVP.md)

## Research

- [Competitive analysis](research/competitive-analysis.md)
- [Market gaps and positioning](research/market-gaps.md)
- [Project name validation](research/project-name-validation.md)
- [Model Context Protocol research](research/mcp-research.md)
- [Agent Skills research](research/agent-skills-research.md)
- [Benchmark strategy](research/benchmark-strategy.md)
- [Local retrieval benchmark](research/retrieval-benchmark.md)

## Architecture

- [System design](architecture/system-design.md)
- [Database design](architecture/database-design.md)
- [Security model](architecture/security-model.md)
- [Memory lifecycle](architecture/memory-lifecycle.md)
- [Retrieval design](architecture/retrieval-design.md)
- [Integration design](architecture/integration-design.md)

## Architecture decision records

- [0001 · Local-first runtime](decisions/0001-local-first.md)
- [0002 · SQLite as canonical storage](decisions/0002-sqlite-storage.md)
- [0003 · MCP stdio for agent integration](decisions/0003-mcp-integration.md)
- [0004 · Python for the initial core](decisions/0004-python-core.md)
- [0005 · Project and worktree identity](decisions/0005-project-isolation.md)
- [0006 · Immutable revisions with a current head](decisions/0006-memory-revisioning.md)
- [0007 · Deterministic Git and file evidence checks](decisions/0007-git-aware-validation.md)
- [0008 · FTS5-first scoped retrieval](decisions/0008-search-strategy.md)
- [0009 · Explicit capture and local trust boundaries](decisions/0009-security-and-privacy.md)
- [0010 · Evidence-aware cross-agent handoff MVP](decisions/0010-mvp-scope.md)
- [0011 · Separate project discovery from confirmed memory](decisions/0011-git-discovery.md)
- [0012 · Review changes from a saved scan](decisions/0012-preflight.md)
- [0013 · Read-only architecture map from saved scans](decisions/0013-git-architecture.md)
