# AgentMemory

**Give your coding agent a project history on day one.**

AgentMemory reads Git history and committed source files locally. Before you save a single memory, your agent can trace a dependency change to its commit, find related tests and tell you which questions the evidence leaves open.

[Try Git Intelligence](#try-git-intelligence) · [Install](#install) · [Session handoff](#try-a-handoff) · [Contribute](#contribute) · [Discussions](https://github.com/emirhannavdar/AgentMemory/discussions)

## Why did we remove Redis?

Imagine joining a project and asking your agent to add caching. It finds Redis in the Git log. Should it bring Redis back?

| What your agent can check | Evidence in this example |
| --- | --- |
| What changed? | One commit added Redis to the cache package. A later commit reverted that change. Both appear in the timeline below. |
| What does the project use today? | The scanned `pyproject.toml` no longer lists Redis. The cache module imports SQLite. |
| Why was Redis removed? | **Reason unknown.** The revert gives no explanation. |
| What should the agent remember? | You review the evidence and decide whether to save a decision, link an existing one or dismiss the finding. |

![Git Intelligence in a sample project showing the Redis addition, its revert and an unknown reason](docs/assets/git-intelligence.png)

**What happens a month later?** If someone changes a file attached to a decision, AgentMemory flags it as `needs_review` and withholds the old text from the agent. You can inspect the original in the dashboard and decide what still applies.

## Try Git Intelligence

**Git Intelligence requires RC2 or newer.** Try it from source on `main` while [RC2](docs/RELEASE_NOTES.md) is in preparation. The [PyPI RC1 package](https://pypi.org/project/agentmemory-local/0.1.0rc1/) predates this feature.

With Git, Python 3.12+ and [uv](https://docs.astral.sh/uv/), clone AgentMemory alongside your project. Replace `my-project` with your existing repository folder.

```sh
git clone https://github.com/emirhannavdar/AgentMemory.git
cd my-project
uv run --project ../AgentMemory agentmemory git scan --dry-run
uv run --project ../AgentMemory agentmemory git scan --limit 200
uv run --project ../AgentMemory agentmemory git overview
uv run --project ../AgentMemory agentmemory dashboard
```

Open **Git Intelligence → Timeline** and filter by **dependency**. The scan reads committed files at HEAD and up to 200 reachable commits. Derived observations stay in local SQLite. To remove scans across linked worktrees, run `uv run --project ../AgentMemory agentmemory git clear`. Saved decisions remain.

With the [source MCP server](docs/MCP.md) registered, try this prompt.

> Before editing the cache module, use git_overview and git_findings to check what changed. Cite the relevant files and commits. Tell me which decisions are confirmed and which questions are still open. Do not modify anything.

[How scans work and what they skip](docs/git-history-intelligence.md) · [Measured results on synthetic repositories](docs/git-discovery-benchmark.md)

## Why use it?

| When you… | AgentMemory helps you… |
| --- | --- |
| Switch agents or start a fresh chat | Resume a checkpoint with the objective, completed work, next steps, blockers and linked decisions. |
| Work on two branches at once | Share memory across linked Git worktrees. An independent clone starts with its own history, even on the same machine. |
| Find two answers to the same question | Compare conflicting values recorded under one decision key. Keep one and archive the alternatives without losing revisions. |
| Hit a familiar error | Search for the solution that worked in this project. |
| Need a smaller context | Limit the response size and inspect estimated savings from local usage counters. |

The CLI, dashboard and MCP server share a local SQLite database. You choose what to save. There is no background chat scraping, hosted memory service or required embedding API.

![AgentMemory — Local project memory for coding agents](docs/assets/banner.png)

## Install

**Python 3.12+ · Git · Windows, Linux and macOS**

[PyPI 0.1.0rc1](https://pypi.org/project/agentmemory-local/0.1.0rc1/) is the first public preview. [Release notes](https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.1.0rc1)

### Ask your agent

Open the target Git project in your coding agent and send this prompt. The agent needs permission to run local commands and register an MCP server.

```text
Install AgentMemory in the current Git project from https://github.com/emirhannavdar/AgentMemory
```

### Or use the terminal

With [uv](https://docs.astral.sh/uv/) installed, run these commands inside the project you want the agent to remember.

```sh
uv tool install agentmemory-local==0.1.0rc1
agentmemory setup --client codex
agentmemory doctor --mcp
```

With pip, install `agentmemory-local==0.1.0rc1` in a dedicated virtual environment and keep that environment available. The command name is `agentmemory`.

Restart your agent session and approve the local server if prompted. The diagnostic reports seven MCP tools on RC1 and ten on the development checkout. [Setup guide](docs/agent-setup.md) · [Troubleshooting](docs/diagnostics.md) · [Uninstall](docs/uninstall.md)

| Client | Setup option | Verified scope |
| --- | --- | --- |
| Codex | `--client codex` | Live writes, reads and handoff on Windows |
| Claude Code | `--client claude` | Configuration and stdio checked. Live sign-in test pending. |
| Cursor | `--client cursor` | Workspace configuration and stdio checked. Live editor test pending. |

## Try a handoff

Use a disposable Git project with at least one commit. Replace `auth.py` with an existing, non-sensitive source file.

**First session**

> Use AgentMemory to save the decision “Cache permission checks per request” with auth.py as evidence. Create a checkpoint linked to that decision. The next step is to test cache invalidation. Give me the checkpoint ID.

**Fresh session in the same project**

> Use AgentMemory session_resume with checkpoint_id YOUR_CHECKPOINT_ID. Tell me the next step and which decisions need review.

Try it again after changing the evidence file. Look for `needs_review` in the returned decision. The checkpoint still tells you what to do next. [MCP tools and context budgets](docs/MCP.md) · [Watch the Codex handoff](docs/assets/codex-handoff.mp4)

## Open the local dashboard

Run `agentmemory dashboard` in the target worktree. Keep the private browser link to yourself. Stop the server with **Ctrl+C**.

**Which agents share my decisions?** Choose **Quick start → View agents** or open **Agents** from the sidebar. Compare the active Git worktree and SQLite file with the local Codex, Claude Code and Cursor registrations. Switching accounts in your client leaves that local memory in place. [Separate work and personal memory](docs/agent-setup.md#separate-work-and-personal-memory) with different clones and database files.

**Dashboard preview.** These screenshots and the recording show the updated source tree with an isolated example project and simulated usage. The published RC1 has an earlier interface. The figures illustrate the UI and do not represent measured savings for your project.

![Dark overview showing a checkpoint, a decision linked to auth.py, usage estimates and health checks](docs/assets/dashboard.png)

Choose **Copy prompt** to take a checkpoint into a new session. Use **Ctrl+K** or **Cmd+K** to find a decision, session or saved fix.

![Recorded dashboard walkthrough showing the review filter, changed file evidence, checkpoint details and prompt copy](docs/assets/handoff.gif)

<details>
<summary>Light theme, health checks and local plugins</summary>

![Light dashboard overview](docs/assets/dashboard-light.png)

Filter **Memory Health** to inspect conflicting values, changed Git evidence and custom findings.

![Memory Health with Git evidence and a conflict expanded](docs/assets/memory-health.png)

Import a [TOML rule](examples/plugins/require-evidence.toml) to highlight missing evidence. Review it before enabling it.

![Local health rules and export templates](docs/assets/plugins.png)

</details>

### Review old decisions

Start with [archive suggestions](docs/dashboard.md#review-old-decisions). Revisions survive archiving. The [backup guide](docs/database-backup.md) explains how to restore a separate database. Scheduled backups run while the dashboard or MCP server is active.

### Export project decisions

Use **Decisions → Export** for Markdown or JSONL. Review the [export rules](docs/dashboard.md#export-project-decisions) before sharing the result.

## How it works

- **Storage** — SQLite with FTS5 for text search. Optional [semantic and hybrid search](docs/semantic-search.md) runs locally on CPU.
- **Retrieval** — MCP clients share project-scoped tools. [Git evidence and decision history](docs/decision-revisions.md) help you review older choices.
- **Privacy** — The agent can send retrieved content to its model provider. Secret filtering is best effort. Keep databases, backups, exports and dashboard links private. [Security policy](SECURITY.md)
- **Usage** — Estimates use four UTF-8 bytes per token for MCP response text. Actual token counts and billing depend on your model. [Measurement details](docs/MCP.md#usage-reports)

[Dashboard and CLI guide](docs/dashboard.md) · [Memory Health](docs/memory-health.md) · [Plugins](docs/plugins.md) · [Architecture and research](docs/README.md)

## Contribute

[Good first issues](https://github.com/emirhannavdar/AgentMemory/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) · [Help wanted](https://github.com/emirhannavdar/AgentMemory/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22) · [Ask a question](https://github.com/emirhannavdar/AgentMemory/discussions/categories/q-a)

One useful contribution is a case where your agent **should have questioned an old decision**. Can you reproduce it with two small files and a checkpoint? Share the expected behavior, the actual result and your OS and client versions in a [sanitized issue](https://github.com/emirhannavdar/AgentMemory/issues/new). Never include private project data or credentials.

Other useful starting points include a live Claude Code or Cursor handoff report, a new [TOML plugin example](examples/plugins), or a regression test for worktree isolation. [Contribution guide](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md)

To work on the source, run these commands from the AgentMemory checkout.

```sh
uv sync --locked --python 3.12
uv run pytest -q
uv run agentmemory dashboard --project demo
```

The named demo is separate from Git memory. Start without `--project` in a Git worktree to see MCP usage for that project.

[MIT license](LICENSE) · [Inter font license](src/agentmemory/dashboard/Inter-OFL.txt)
