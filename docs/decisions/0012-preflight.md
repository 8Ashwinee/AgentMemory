# 0012 — Review changes from a saved scan

Accepted for the RC4 source candidate.

## Decision

Use one read-only analysis service for CLI, MCP and Dashboard. Keep scan consent local. The two MCP entry points accept paths or a package and a response budget. Operators manage explicit evidence separately through the CLI or the authenticated local dashboard. Existing clients can continue using the original ten tools.

## Data lifecycle

SQLite link tables use project IDs. Revision zero denotes the current decision. An insert into decision revisions snapshots the links and marks current ones pending. Deletion triggers clean up explicit links. Existing file evidence stays in its original table. Discovery format 3 stores mode transitions for exact inverse matching. Stable finding keys omit this auxiliary field so unchanged reviews survive refresh.

## Tradeoffs

An explicit path narrows a broad commit. A scope-limited snapshot can miss changes outside its window. Missing citations, ambiguity and stale files require manual investigation. Reports rank whole records before truncation. Agent prompts can recommend a check but cannot enforce one. No background scanner, external inference service or new runtime dependency is required.
