# 0013 — Read-only architecture map from saved scans

Accepted for post-0.1.0 development (targeted for 0.2.0).

## Decision

Add a shared, read-only architecture analysis package under `src/agentmemory/git_intelligence/architecture/` with separate modules for graph construction (`graph.py`), conservative layer inference (`layers.py`), report assembly and UTF-8 byte-budget packing (`report.py`), and the shared query boundary (`service.py`). Expose one service through `agentmemory git architecture`, the read-only `git_architecture` MCP tool, and the **Git Intelligence → Architecture** dashboard tab.

## Design rules

1. **Reuse existing scan data.** Consume existing `import`, `package`, `package_edge`, `unresolved`, `manifest` and historical commit rows without bumping `snapshots.FORMAT`. Limit initial coverage to Python module/package facts and JS/TS workspace/manifest facts that existing parsers produce reliably.
2. **Never infer layers from directory names.** Compute layers strictly from acyclic directed dependency degrees (`entry`, `intermediate`, `foundation`). Mark isolated nodes, cyclic nodes and unparsed JS/TS files as `unclassified` with explicit `basis: "inferred"` and reasons.
3. **Surface ambiguity and cycles explicitly.** Separate exact SCC cycle presence (`has_cycles`, `cyclic_components`, `cyclic_nodes`) from bounded elementary cycle enumeration (capped by length, count and a graph-wide deterministic DFS visit limit). Validate full dotted Python import paths against module paths in the same package before accepting `source.py` stem-only candidates, and attribute commits from the first real file change in `--topo-order`. Report ambiguous same-named Python module imports (with candidate paths) and missing imports (excluding stdlib and declared manifest dependencies) under `unresolved`.
4. **Zoom progressively.** Summarize large multi-package graphs at package level with per-package rollups and drill down to modules when `package` is specified.
5. **Preserve budgets and isolation.** Enforce 1,024–32,768 UTF-8 byte budgets with intact citations and exact omission counts. Use compact abbreviated cycle records (`details_abbreviated: true`) when full edge arrays exceed a small budget, and preserve `has_cycles`/`omitted_cycles`/`cycles_incomplete` whenever a cycle is omitted. Keep queries strictly read-only across Git and SQLite, and preserve worktree and clone isolation.

## Tradeoffs

Static Python AST imports miss dynamic imports, star re-exports and cross-package runtime aliases. JS/TS file-level imports are intentionally deferred until a bounded static parser is added without widening trust boundaries.
