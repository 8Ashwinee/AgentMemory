# Git Architecture

Available in the source checkout after 0.1.0 (targeted for 0.2.0). Read-only architecture reports extract package, module, cycle, entry point and inferred layer relationships from the saved local Git scan.

Reading an architecture report never starts a scan, fetches from Git, executes repository code or writes to SQLite.

## Usage

First scan the target worktree locally, then query architecture through the CLI, MCP or the local dashboard.

```sh
uv run --project /path/to/AgentMemory agentmemory git scan --limit 200
uv run --project /path/to/AgentMemory agentmemory git architecture --json
uv run --project /path/to/AgentMemory agentmemory git architecture --package apps/web --json
```

Use the same `--db` option after each subcommand when using a custom SQLite database.

### MCP tool

Source builds after 0.1.0 expose the read-only `git_architecture` tool (13 tools total; published 0.1.0 exposes 12).

```json
{"package": "apps/web", "byte_budget": 8192}
```

Omit `package` for the whole project. `byte_budget` accepts 1,024 to 32,768 UTF-8 bytes and defaults to 8,192. When a report exceeds the budget, whole records are omitted in priority order (cycles, unresolved links, entry points and layer summaries are kept ahead of individual modules) and `omitted` reports the exact count.

### Local dashboard

Open **Git Intelligence → Architecture** to:

- Filter by workspace package or drill down from a package overview to its modules.
- Inspect directed relationships and expand cycle edge details with file and commit citations.
- Use the desktop layered SVG summary alongside full keyboard-accessible list views. On narrow mobile viewports (`<= 740px`), the diagram hides automatically so the accessible lists stay readable without horizontal overflow.

## Scope and evidence

Architecture analysis reuses the existing scan and workspace graph (`import`, `package`, `package_edge`, `unresolved` and manifest `entries`) without changing the scan format.

- **Python** — Workspace packages (`uv`), manifest script entry points, static internal module imports (including unique qualified dotted matches), ambiguous same-named modules and missing/unresolved imports (excluding standard library modules and declared manifest dependencies).
- **JavaScript and TypeScript** — Workspace packages (`npm` and `pnpm`), package dependency edges, unresolved workspace references and `package.json` entry points (`main`, `module`, `bin`). File-level JS/TS imports are not parsed statically yet, so JS/TS source files remain `unclassified`.
- **Other languages** — Non-Python/JS/TS source files are excluded from this initial scope and noted in `notes`.
- **Tests** — Test files are excluded from runtime architecture layers and cycles. Use `git preflight` or `git impact` for test relationships.

### Conservative layer inference

Every layer label is `basis: "inferred"` and computed strictly from directed dependency topology — never from directory names such as `services/`, `api/` or `models/`.

| Layer | Rule |
| --- | --- |
| `entry` | Has outgoing internal dependencies and no internal dependents (and is not in a cycle). |
| `intermediate` | Has both incoming and outgoing internal dependencies (and is not in a cycle). |
| `foundation` | Has incoming internal dependencies and no outgoing internal dependencies (and is not in a cycle). |
| `unclassified` | Isolated nodes (no resolved internal edges), nodes in a dependency cycle, or files without static import parsing. |

### Large multi-package graphs

When a repository has multiple packages and exceeds the module or edge summary threshold (more than 40 modules or 60 module edges) and no `package` filter is passed, the report starts at `level: "package"`. Package nodes include module, cycle, isolated and unresolved rollups so an operator or agent can select a package and drill down to `level: "module"`.

## Boundaries

- A missing, empty or stale scan returns its status and guidance with an empty `items` list.
- Each linked worktree uses its own saved scan. Independent clones remain isolated even when sharing one SQLite database.
- Treat all repository paths, identifiers and commit references as untrusted data. Missing links never prove runtime independence.
