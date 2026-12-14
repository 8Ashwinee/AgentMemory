# Project status

Updated **2026-12-14**. Current phase **Phase 1 — Memory Core**.

## Completed

- Inspected the Desktop AgentMemory repository, root README, MIT LICENSE and baseline Git status. At start, main tracked origin/main. Existing untracked .idea/ content was outside the documentation scope.
- Inspected 25 competitor/adjacent repositories including the 16 requested URLs, and researched issue signals, name collisions and current MCP and Agent Skills material.
- Drafted the English design, benchmark protocol, proposed scope, ten ADRs, roadmap and linked documentation index.
- Implemented SQLite-backed decision creation, retrieval, revision history and archiving, with project-scoped CLI commands.
- Added FTS5 search for decision titles and bodies. Older databases are backfilled on first use, and SQLite triggers keep the index in sync. Search only returns active decisions in the selected project.

To search an existing database:

```powershell
uv run agentmemory search --db .\cli-demo.sqlite3 --project project-a --query "SQLite" --limit 5
```

Search matches all supplied words and orders matches by FTS5 relevance. The first search of an older database needs write access to build the index. Subsequent searches open the database read-only.

## Pending and gates

- **In progress:** Phase 1 storage and CLI validation. Git-based project resolution and evidence checks are still pending.
- **Pending validation:** live competitor fixture, user interviews, exact host compatibility, reproducible performance measurements and release name eligibility.
- **Research limitations:** Public GitHub API rate limits left some contributor, commit and release fields unknown.

## Decisions

- **Existing or accepted baseline:** repository is currently named AgentMemory and contains an MIT LICENSE. User-set objectives include local data and zero mandatory infrastructure spend.
- **Proposed:** local modular monolith, Python/SQLite/FTS5, one private store per user with project-bound access, stdio MCP and the five-tool minimum, explicit writes and immutable revisions, and conservative Git/file evidence validation. See the [ADR index](README.md#architecture-decision-records).
- **Accepted ADRs:** none.

## Known risks and open questions

Closest competitors may match usability and quality. Explicit capture may be skipped. Windows path, permission and tool process behavior need live testing. Git evidence shows contextual compatibility and can have false review signals. Current project storage gives no protection against other code running with the same filesystem permissions. Token savings, install speed and cross-agent correctness are unmeasured. Decide whether to prioritize explicit Git-aware handoff, whether to accept the single-store isolation model, trial names and the acceptable first-host release boundary.

## Next recommended actions

Implement and validate project binding and basic Git evidence. Run the same synthetic comparison with Continuity, Totem and deja-vu before making differentiation claims. Conduct exact name checks before package publishing.
