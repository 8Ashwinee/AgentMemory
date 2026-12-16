# Open-Source Growth Audit, Launch Pack & 30-Day Strategy

Date: **2026-12-16** · Repository: [emirhannavdar/AgentMemory](https://github.com/emirhannavdar/AgentMemory) · PyPI: [agentmemory-local 0.1.0](https://pypi.org/project/agentmemory-local/0.1.0/)

## 1. Baseline snapshot (2026-12-16)

| Metric | Value at start | Value after session |
| --- | --- | --- |
| GitHub Stars | 0 | 0 (organic growth tracked over 30 days) |
| GitHub Forks | 0 | 0 |
| Watchers | 1 | 1 |
| Human Contributors | 1 (`emirhannavdar`, 77 commits) + `dependabot[bot]` | 1 (2 active volunteers on #31 & #41; 4 new scoped issues #65–#68) |
| Open Issues | 15 | 19 (15 existing + 4 new scoped post-0.1.0 issues) |
| Published Releases | `v0.1.0` (PyPI + GitHub, 12 MCP tools) | `v0.1.0` preserved; `main` synced with Git Architecture (13 MCP tools) |
| Cross-platform CI on `main` | Passed on `199e823` | Passed on `23a1ae0` ([Run #49820994194](https://github.com/emirhannavdar/AgentMemory/actions/runs/49820994194): Windows, Linux, macOS) |
| External Directory PRs / Listings | 0 | 2 awesome-list PRs + 1 community MCP directory submission (`TensorBlock#10132`) |
| GitHub Discussions | 4 (#28, #46, #52, #61) | 5 (added [#69](https://github.com/emirhannavdar/AgentMemory/discussions/69)) |

## 2. Competitor & market synthesis

### How leading open-source coding-agent memory projects grow

Reviewing active projects in `docs/research/competitive-analysis.md` and live GitHub lists (`claude-mem`, `mem0`, `hindsight`, `rohitg00/agentmemory`, `basic-memory`, `mcp-memory-service`, `deja-vu`, `continuity`, `totem`, `serena`, `AtMem`, `Selvedge`) highlights five recurring organic growth drivers:

1. **Zero-friction first run in under 60 seconds:** Developers star and try tools they can install with one command (`uv tool install` or `uvx`) on an existing local repo without creating cloud accounts, setting API keys, or configuring Docker/Postgres/Neo4j.
2. **A concrete, immediately recognizable failure mode:** Broad claims like "infinite memory for AI" blur together. Tools that anchor on one unmistakable developer pain point—such as an agent reintroducing a reverted dependency or editing a file whose rationale changed—convert readers into testers.
3. **Ecosystem directory presence:** Downstream clients and marketplaces (Official MCP Registry, Glama, PulseMCP, Smithery, TensorBlock, curated `awesome-agent-memory` lists) account for sustained long-tail discovery well after launch day.
4. **Honest boundaries and reproducible verification:** Experienced engineers distrust hype and fabricated token-saving claims. Explicit limits (`unknown` risk on partial scans, `unclassified` layers when edges are absent, reproducible synthetic fixtures) earn credibility on Hacker News, Reddit, and GitHub.
5. **Well-scoped contributor entry points:** New contributors rarely land a huge architectural rewrite as their first PR. Concrete, self-contained issues citing exact files, acceptance criteria, and test commands (as already demonstrated by volunteers on #31 and #41) turn readers into repeat contributors.

### AgentMemory's real competitive advantages

1. **Git Intelligence before your first saved chat:** Unlike transcript-only or chat-memory stores, AgentMemory reads local committed Git objects and manifests immediately to surface dependency additions/removals, explicit reverts, exact inversions, exact rename chains, co-changes, and workspace graphs (`npm`, `pnpm`, `uv`).
2. **Git-grounded decision freshness:** Decisions carry file SHA-256 digests and Git ancestry checks. When underlying code changes, AgentMemory flags `needs_review` and withholds stale advice rather than silently injecting outdated rules.
3. **Honest Historical Change Risk (`main`):** Combines repeated fixes, reversals, linked errors, and stale decisions per file while explicitly reporting `unknown` whenever scan coverage is incomplete—never pretending missing history means low risk.
4. **Topology-only Git Architecture (`main`):** Extracts package/module edges, exact Tarjan SCC cycle presence separated from bounded cycle examples, full dotted Python import validation, and strictly graph-inferred layers without guessing from directory names, packed into deterministic UTF-8 budgets in $O(N)$ time.
5. **Local-first cross-agent handoff with worktree/clone isolation:** One local SQLite/FTS5 store + loopback web dashboard + stdio MCP server shared across Codex, Claude Code, and Cursor. Linked worktrees share decisions while scanning separately; independent clones stay isolated; MCP responses enforce 1,024–32,768 UTF-8 byte budgets with zero mandatory cloud, GPU, or API keys.

## 3. Completed repository, contributor & community actions

### Repository optimizations
- Updated GitHub repository **About** description and swapped generic `ai`/`llm` topics for high-discovery `mcp-server` and `git-intelligence`.
- Added `.github/ISSUE_TEMPLATE/config.yml` linking directly to Q&A Discussions, the 2-minute Redis walkthrough, and `SECURITY.md`.
- Upgraded the top fold of `README.md` with a 30-second capability matrix, one-block quick install, and factual comparison table against plain Markdown notes and hosted memory APIs while preserving `0.1.0` PyPI pins (`tests/test_release_docs.py` passing).
- Refreshed `CONTRIBUTING.md`'s contribution map to remove already-closed issues (#37, #47, #49) and link the four new post-0.1.0 issues (#65–#68).

### New contributor issues opened
- **Beginner (`good first issue`, `help wanted`, `enhancement`):** [#65 — CLI: add `--budget` option to `git architecture` to inspect MCP byte-budget output](https://github.com/emirhannavdar/AgentMemory/issues/65)
- **Beginner (`good first issue`, `help wanted`, `documentation`):** [#66 — MCP Registry: add `server.json` manifest and publishing guide for `registry.modelcontextprotocol.io`](https://github.com/emirhannavdar/AgentMemory/issues/66)
- **Intermediate (`help wanted`, `enhancement`):** [#67 — Git Architecture: parse static relative JavaScript and TypeScript imports](https://github.com/emirhannavdar/AgentMemory/issues/67)
- **Advanced (`help wanted`, `enhancement`):** [#68 — Git Intelligence: separate file-level coverage gaps from repository-wide partial scan state in historical risk](https://github.com/emirhannavdar/AgentMemory/issues/68)

### Published community & directory submissions
- **GitHub Discussions:** [#69 — AgentMemory 0.1.0 is on PyPI — plus Historical Risk & Git Architecture on main](https://github.com/emirhannavdar/AgentMemory/discussions/69)
- **Awesome Agent Memory (Mnemoverse):** [PR #136 — Add AgentMemory to MCP memory servers](https://github.com/mnemoverse/awesome-agent-memory/pull/136)
- **Awesome Agent Memory (TeleAI-UAGI):** [PR #273 — Add AgentMemory to emerging memory projects](https://github.com/TeleAI-UAGI/Awesome-Agent-Memory/pull/273)
- **TensorBlock Awesome MCP Servers (community directory):** [Issue #10132 — Add MCP server: AgentMemory](https://github.com/TensorBlock/awesome-mcp-servers/issues/10132) (automated draft PR [#10133](https://github.com/TensorBlock/awesome-mcp-servers/pull/10133))

### Directories deferred due to explicit upstream rules (do not violate)
- `modelcontextprotocol/servers`: retired third-party README listings; publish to `registry.modelcontextprotocol.io` via `server.json` (#66).
- `wong2/awesome-mcp-servers`: closed to PRs; submit via web form at `https://mcpservers.org/submit`.
- `punkpeye/awesome-mcp-servers` (99k stars): requires a verified Glama listing backlink in `README.md` before PR review; claim/register on `glama.ai/mcp/servers` first if you choose to add a Glama link.
- `hesreallyhim/awesome-claude-code` (60k stars): requires repository age >= 14 days (eligible on/after **2026-12-25**) or >= 100 stars, and requires human web-UI form submission (`gh` CLI submissions are explicitly forbidden).
- `Sagargupta16/awesome-mcp-servers` (589 stars): requires the PR author to star the upstream repo before auto-merge; left for maintainer opt-in.

## 4. Publish-ready drafts for external channels

> Do not post duplicate content on Reddit. Do not post on LinkedIn. Review each platform's current rules and pinned showcase threads before posting.

### A. Hacker News / Show HN (author brief — write in your own voice)

Hacker News guidelines prohibit posting AI-generated or AI-edited text verbatim. Use these verified facts to write your own title and opening comment from scratch:

- **Suggested title pattern (rewrite in your own words):** `Show HN: AgentMemory – Local SQLite memory and Git risk/architecture map for coding agents`
- **URL:** `https://github.com/emirhannavdar/AgentMemory`
- **Concrete points to include in your own first comment:**
  - The core problem: a fresh coding session suggests re-adding a dependency (like Redis) that was previously added and reverted, or edits a file whose rationale drifted—without checking Git history or verifying whether saved notes still match the current bytes on disk.
  - How it works: Python 3.12+, local SQLite/FTS5, stdio MCP server (`12` tools in `0.1.0` on PyPI; `13` on `main`), optional CPU embeddings, local loopback dashboard. Zero cloud accounts, zero API keys, zero telemetry.
  - Explicit design stance: raw Git observations stay separate from human-confirmed decisions; incomplete scans yield `unknown` historical risk rather than false `low` risk; `git architecture` infers layers strictly from dependency topology (never folder names) and separates exact Tarjan SCC cycle presence from bounded cycle examples.
  - Honest limitations: live cross-session handoff is verified on Windows Codex, while live authenticated Claude Code and Cursor handoffs are still pending external reports; JS/TS file-level imports are not parsed statically yet (tracked in #67).
  - Reproducible 2-minute check: `uv tool install agentmemory-local==0.1.0` + `docs/redis-walkthrough.md`.

### B. Reddit — `r/LocalLLaMA` (Biweekly Project Showcase thread, post-0.1.0 angle)

*Check the current pinned Project Showcase megathread and account rules first. Distinct from the earlier RC2 draft in `docs/launch.md`.*

> **AgentMemory 0.1.0 + Git Architecture on `main` (MIT, local SQLite + MCP, zero API keys)**
>
> I maintain AgentMemory, a local-first Python 3.12+ CLI, loopback dashboard, and stdio MCP server for coding agents (Codex, Claude Code, Cursor).
>
> What changed since the early previews:
> - `0.1.0` is live on PyPI (`uv tool install agentmemory-local==0.1.0`) with `git_preflight`, `git_onboarding`, file SHA-256 evidence validation (withholding stale advice if a cited file changed), linked worktree sharing, independent clone isolation, and strict UTF-8 context budgets (1,024–32,768 bytes).
> - On `main` (0.2.0 track), I added read-only **Historical Risk Analysis** (`git risk`) and **Git Architecture** (`git architecture` / `git_architecture`), which extracts Python module imports, Python/JS/TS workspace packages, exact SCC cycle presence, and topology-based layers without guessing from folder names. Even at a 1,024-byte budget for small local models, cycles degrade to compact records (`details_abbreviated: true`) or explicit `omitted_cycles` flags so tight context limits never produce false negatives.
>
> Everything runs locally in SQLite/FTS5 with no external LLM calls or cloud storage. If you run local models with MCP on tight context budgets, I would appreciate feedback on which signals matter most first in a 1–2 KB pre-edit payload.
>
> Repo: https://github.com/emirhannavdar/AgentMemory

### C. Reddit — `r/Python` (Weekly Showcase Thread, post-0.1.0 angle)

*Post inside the pinned Showcase Thread per `r/Python` rules.*

> **What My Project Does:** AgentMemory (`agentmemory-local` on PyPI, MIT, Python 3.12+) is a local SQLite/FTS5 CLI, loopback web dashboard, and MCP stdio server that lets coding agents inspect Git history, historical file risk, module/package dependency cycles, and human-confirmed architectural decisions before editing code.
>
> **Target Audience:** Python and monorepo developers using Codex, Claude Code, or Cursor across multiple sessions or Git worktrees who want local, auditable context without cloud services or telemetry.
>
> **Comparison:** Unlike plain Markdown notes (`AGENTS.md`), AgentMemory checks saved decisions against working-tree SHA-256 digests and Git ancestry, withholding stale advice when evidence drifts. Unlike hosted memory APIs, everything stays in local SQLite (`ast` + `tomllib` + Git plumbing, zero project code execution). On `main`, `git architecture` validates full dotted Python import paths against package modules (avoiding false cycles from third-party stem collisions like `thirdparty.utils` vs `local/utils.py`) and packs JSON responses into UTF-8 byte budgets in $O(N)$ incremental time.
>
> **Try it in a disposable repo:** `uv tool install agentmemory-local==0.1.0 && agentmemory git scan --limit 200 && agentmemory dashboard`
>
> Repo & contributor issues (`good first issue` / `help wanted`): https://github.com/emirhannavdar/AgentMemory

### D. Reddit — `r/mcp` (Showcase / Community Feedback)

*Verify `r/mcp` self-promotion rules before posting.*

> **AgentMemory (MIT, local stdio MCP server): Git preflight, historical risk, architecture cycles, and worktree-isolated memory**
>
> I built AgentMemory as a local stdio MCP server (`agentmemory-local` on PyPI, `12` tools in `0.1.0`, `13` on `main`) backed by SQLite/FTS5 with no cloud backend or API keys.
>
> Key MCP design choices I would love feedback on from other MCP builders:
> - **Read-only Git tools (`git_overview`, `git_findings`, `git_explain`, `git_preflight`, `git_onboarding`, `git_architecture`):** MCP calls never trigger silent scans, git fetches, or project-DB writes—operators control when a worktree scan runs.
> - **Strict UTF-8 byte budgets (1,024–32,768 bytes, default 8,192):** Whole records are ranked by severity (cycles, stale decisions, unresolved imports first) and packed with exact `omitted` / `omitted_cycles` counts so tight budgets never fabricate clean results.
> - **Worktree identity:** Linked Git worktrees share confirmed decisions while scanning separately; independent clones are isolated automatically.
>
> Codex handoffs are verified on Windows; I am especially looking for sanitized setup/handoff reports from Claude Code and Cursor users.
>
> https://github.com/emirhannavdar/AgentMemory

### E. Dev.to — Technical Article Draft (Educational, with AI Disclosure)

> **Title:** Why Coding Agents Keep Reintroducing Reverted Code (and How Git-Grounded Memory Prevents It)
> **Tags:** `python`, `git`, `mcp`, `opensource`
>
> *Disclosure: This article was drafted with AI assistance and verified against AgentMemory's local test suite and synthetic Git fixtures.*
>
> Every developer using coding agents across multiple sessions eventually hits the same failure mode: a new session sees an obvious optimization—say, adding Redis caching—and writes a clean PR for it, completely unaware that the team tried and reverted that exact dependency two weeks ago.
>
> Plain prompt notes (`AGENTS.md`) help until the codebase moves. Once a file is renamed or its manifest changes, static Markdown keeps presenting outdated advice with full confidence.
>
> #### Three design principles that changed how I approach agent memory
>
> 1. **Separate observations from decisions.** A Git revert tells you *what* was undone, not *why*. Treating a revert commit as an automatic prohibition invents rationale that does not exist. Keep raw Git observations read-only and separate from human-confirmed decisions.
> 2. **Verify freshness on read, not trust on write.** Record the Git commit and SHA-256 digest of cited files when a decision is saved. On read, recheck working-tree bytes and Git ancestry. If the evidence drifted, withhold the stale body and surface `needs_review` with the exact commit and file path.
> 3. **Never turn missing coverage into a clean bill of health.** Whether you are estimating historical file risk or detecting dependency cycles inside a 1,024-byte MCP context window:
>    - In risk analysis, a shallow or partial scan should report `unknown`, never `low`.
>    - In static architecture graphs, infer layers strictly from directed dependency edges—never guess from folder names like `services/` or `api/`, and separate exact strongly-connected-component cycle presence from bounded cycle examples.
>
> #### Inspecting your own repo locally
>
> You can test this workflow locally with Python 3.12+ and `uv` in any disposable Git repository without creating an account or sending code to a memory cloud:
>
> ```sh
> uv tool install agentmemory-local==0.1.0
> agentmemory git scan --limit 200
> agentmemory git preflight --file services/catalog.py
> agentmemory dashboard
> ```
>
> All storage stays in a local SQLite/FTS5 file, and the same read-only analysis service powers the CLI, local dashboard, and MCP stdio server. Configure your client in the target worktree with one of:
>
> ```sh
> agentmemory setup --client codex
> agentmemory setup --client claude
> agentmemory setup --client cursor
> ```
>
> If you are experimenting with local MCP memory servers or have a real example where a coding agent should have questioned an older decision, I would love to hear how you handle stale context: https://github.com/emirhannavdar/AgentMemory

## 5. Open-source integration opportunities

1. **Official MCP Registry (`registry.modelcontextprotocol.io`):** Complete [#66](https://github.com/emirhannavdar/AgentMemory/issues/66) following the required PyPI ownership sequence ([MCP Registry package types](https://modelcontextprotocol.io/registry/package-types)):
   1. Prepare and validate `server.json` (`"name": "io.github.emirhannavdar/agentmemory"`, `"registryType": "pypi"`, `"identifier": "agentmemory-local"`).
   2. Keep the PyPI ownership marker `<!-- mcp-name: io.github.emirhannavdar/agentmemory -->` in `docs/PYPI.md` (configured via `pyproject.toml` `readme = "docs/PYPI.md"`).
   3. Publish the matching PyPI release (`0.2.0`) containing that `docs/PYPI.md`.
   4. Verify live PyPI package metadata exposes the ownership marker.
   5. Publish `server.json` to `registry.modelcontextprotocol.io`.
   Third-party directories (such as PulseMCP, Glama, and Smithery) can be verified or submitted separately according to each directory's own listing process.
2. **Zero-install `uvx` launch ergonomics:** Document and test `uvx --from agentmemory-local agentmemory-mcp --worktree <path>` in MCP client examples so users can trial the server with one JSON block.
3. **Complementary workflow with symbol-navigation MCP servers (e.g., Serena) and `AGENTS.md`:** Publish a short guide showing how static `AGENTS.md` rules, symbol-level code navigation, and AgentMemory's Git-verified decision/risk/architecture memory complement each other without overlapping.
4. **Live Claude Code and Cursor verification:** Turn the first community handoff reports from Discussion [#69](https://github.com/emirhannavdar/AgentMemory/discussions/69) into documented, verified client guides in `docs/agent-setup.md`.

## 6. 30-day organic growth roadmap

| Window | Focus | Concrete actions | Success signal |
| --- | --- | --- | --- |
| **Days 1–7** | Foundation & first wave | Monitor & respond to PRs on `mnemoverse#136`, `TeleAI#273`, and community directory issue `TensorBlock#10132` (draft PR `#10133`). Support volunteers on `#31` and `#41` with fast PR reviews (<24h). Submit web form on `mcpservers.org/submit` and check third-party directory submission flows (Glama, PulseMCP, Smithery) individually. | Directory listings live; first external PR merged; zero stale PRs. |
| **Days 8–14** | Technical storytelling & `0.2.0` / Registry prep | Publish the Dev.to technical article (with AI disclosure) and post in `r/Python` Showcase Thread and `r/LocalLLaMA` Project Showcase (do not duplicate across subs on the same day). Prepare and validate `server.json` (#66) and verify the `<!-- mcp-name: io.github.emirhannavdar/agentmemory -->` marker in `docs/PYPI.md` ahead of `0.2.0`. | Independent install reports; Claude Code / Cursor handoff confirmations; `server.json` validated locally. |
| **Days 15–21** | Release `0.2.0`, Official MCP Registry & Show HN | Follow the ordered release sequence: release `0.2.0` on PyPI (bundling Historical Risk, Git Architecture, 13 MCP tools, and the `docs/PYPI.md` ownership marker) -> verify live PyPI metadata -> publish `server.json` to `registry.modelcontextprotocol.io`. On/after **2026-12-25** (repo age >= 14 days), submit human web form to `hesreallyhim/awesome-claude-code`. Write your own Show HN submission around `0.2.0` and stay online for technical Q&A. | Verified `0.2.0` PyPI installs; Official MCP Registry live after PyPI check; technical Q&A turning into real issues. |
| **Days 22–30** | Contributor retention & ecosystem | Triage all community issues from Show HN / Reddit / Discussions into clean `good first issue` / `help wanted` tasks. Review and merge JS/TS static import (#67) or per-file risk (#68) contributions. Optionally add Glama backlink and submit to `punkpeye/awesome-mcp-servers`. | Repeat external contributors; documented real-world workflows; healthy issue velocity. |
