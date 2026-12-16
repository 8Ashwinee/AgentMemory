# Roadmap

## From RC4 to 0.1.0

[RC4](PROJECT_STATUS.md#rc4-release) shipped [pre-change reviews](preflight.md). Before a stable release, collect reproducible reports on setup, missing evidence and stale decisions. Prioritize data loss, cross-project leakage and incorrect evidence over feature requests. Recheck upgrades and restores against the final build. Track live client coverage separately in the [stable checklist](stable-release-checklist.md).

Future work includes architecture layers, wider branch scope and partial inversions. [Release checklist](rc4-checklist.md).

## Git Intelligence contribution tracks

| Area | Next outcome |
| --- | --- |
| Evidence | [Exercise rewritten and shallow history](https://github.com/emirhannavdar/AgentMemory/issues/45) before trusting an old scan. |
| Context | [Extend context measurements](https://github.com/emirhannavdar/AgentMemory/issues/36) and keep unknown reasons distinct from omitted answers. |
| Coverage | Improve package-level evidence for monorepos and surface gaps in static analysis. |
| Usability | Help newcomers reproduce a scan and inspect the evidence without sharing private repository data. |

Find [open contribution tasks](https://github.com/emirhannavdar/AgentMemory/issues) or [propose a workflow](https://github.com/emirhannavdar/AgentMemory/discussions/categories/ideas). These are directions for contributors, without a promised release date.

## Current preview milestone

Git discovery shipped in [RC2](https://pypi.org/project/agentmemory-local/0.1.0rc2/). RC3 adds workspace maps, exact rename chains, scan comparisons and checkpoint changes. Extend the [budget benchmark](git-context-benchmark.md) to larger mixed-language histories and check the [stable criteria](stable-release-checklist.md). Keep scan consent local. [Implementation and limitations](git-history-intelligence.md)

RC2 includes [health reports](memory-health.md), [TOML plugins](plugins.md), error management, project preferences and scheduled backups. See the release evidence and outstanding client checks in the [preview checklist](preview-release.md). The original planning milestones below provide historical context.

Planning baseline 2026-12-11. Delivery and performance targets are proposals. The core has a zero mandatory infrastructure budget.

## Phase 0 — Research and Design

- **Objective:** Select a problem and design the minimum approach that can test it.
- **Deliverables:** Competitor and market matrix, name screening, standards research, benchmark protocol, architecture, ADRs and a scoped MVP.
- **Dependencies:** Public sources, developer maintainer feedback and access to selected host versions for later comparisons.
- **Acceptance:** All documents linked and internally consistent; product hypotheses, evidence limits and open decisions visible.
- **Risks:** Existing tools cover the proposed workflow, or sampled issues overstate demand.
- **Checklist:** [x] Source and design documentation prepared. [ ] Maintainer decision. [ ] Live competitor fixture and product positioning validation.

## Phase 1 — Memory Core

- **Objective:** Deliver a reliable local CLI for one developer.
- **Deliverables:** uv/Python packaging, scoped SQLite and FTS5, CRUD, revision CAS, bounded evidence checks, secret controls and test fixtures.
- **Dependencies:** Approval of Phase 0 and relevant ADRs, FTS5 on distributions and named Python/Git baselines.
- **Acceptance:** One CLI writes, reads and updates fixture decisions with correct eligibility. Two processes preserve data under retries and contention. Recovery and deletion verified.
- **Risks:** Path binding, permissions, FTS tokenization and SQLite busy behavior.
- **Checklist:** [x] Scaffold and schema. [x] Implement scoped CLI. [x] Verify backup and purge locally on Windows and Ubuntu under WSL. [ ] Verify hosted CI on Windows, Linux, and macOS.

## Phase 2 — Agent Integration

- **Objective:** Demonstrate cross-agent handoff from two fresh sessions.
- **Deliverables:** Five stdio tools, versioned schemas, manual host configuration, local smoke tests, checkpoint/resume and optional skill trial.
- **Dependencies:** Phase 1, supported SDK and real Claude Code/Codex builds.
- **Acceptance:** A receiving host resumes the correct checkpoint with withheld stale decisions explained, under budget and without project leaks.
- **Risks:** Host versions, plugin settings, startup failures and low voluntary checkpoint use.
- **Checklist:** [x] Windows SDK interoperability and live Codex handoff. [x] Local configuration and diagnostics guide. [ ] Authenticated Claude Code handoff. [ ] A/B compare against a manual note.

## Phase 3 — Intelligent and Reliable Memory

- **Objective:** Improve retrieval and review with measured evidence.
- **Deliverables:** Cross-lineage conflict review, search ranking and deduplication. Local hybrid search uses optional CPU embeddings and a SQLite vector cache. A vector extension remains an option for larger corpora.
- **Dependencies:** Benchmark fixture, representative queries and evidence quality labels.
- **Acceptance:** Review actions remain deterministic, no degradation of isolation or eligibility, measured value before committing a model dependency.
- **Risks:** False conflicts, reindex cost, cross-platform model packaging and budget growth.
- **Checklist:** [x] Implement conflict review, optional semantic and hybrid search, and vector caching. [x] Compare search modes on the synthetic retrieval fixture. [ ] Verify retrieval quality on independent and larger datasets. [ ] Measure context and token budgets. [ ] Evaluate deduplication.

## Phase 4 — Open Source Release

- **Objective:** Release a documented and supportable package under the repository's MIT license.
- **Deliverables:** Confirmed package name, English README and CONTRIBUTING, PyPI/GitHub distribution, demo GIF/video, CI, security and release checklist.
- **Dependencies:** Supported host matrix, fixture evidence, maintainer-approved name and authenticated release path.
- **Acceptance:** Clean installation from declared channels, three-platform checks, public reproduction steps, privacy notes and verified clean release artifacts.
- **Risks:** Naming conflicts, packaging errors, accidental sensitive example data, unsupported performance claims.
- **Checklist:** [ ] Approve public positioning. [ ] Verify publishing names. [ ] Validate artifacts and docs. [ ] Publish only with maintainer authorization.

## Phase 5 — Ecosystem and Growth

- **Objective:** Increase successful use and meaningful contributions with an affordable maintenance surface.
- **Deliverables:** Validate Cursor/Grok Build and other client versions, compatibility guides, contributor fixtures and published token/latency results. Evaluate local dashboard and extension API on demand.
- **Dependencies:** Usage feedback, confirmed privacy boundaries and ownership capacity.
- **Acceptance:** Additional hosts pass the same tool and scope cases. New capabilities have measured demand and documentation owners.
- **Risks:** Adapter churn, maintainer workload and broader capture/exposure.
- **Checklist:** [ ] Interview adopters. [ ] Validate additional clients. [ ] Publish benchmarks. [ ] Prioritize any dashboard or plugin proposal using evidence.
