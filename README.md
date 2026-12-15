# AgentMemory

![AgentMemory — Local project memory for coding agents](docs/assets/banner.png)

[Install](#install) · [Try a handoff](#try-a-handoff) · [Dashboard](#open-the-local-dashboard) · [Contribute](#contribute) · [MIT](LICENSE)

**When an agent remembers a decision, how does it know the code still agrees?**

You told your agent to cache permission checks for one request. A week later, someone changes `auth.py` to cache them for an entire session. A search for “permissions” still finds the original decision. Acting on it could now introduce a bug.

AgentMemory can attach a Git commit and file fingerprints to that decision. When the file changes, the MCP tools flag the decision as `needs_review` and withhold the old text. You can inspect the original in the dashboard and decide what still applies. A changed file is a reason to check, not proof that a decision is wrong.

## Why use it?

| When you… | AgentMemory helps you… |
| --- | --- |
| Switch agents or start a fresh chat | Resume a checkpoint with the objective, completed work, next steps, blockers and linked decisions. |
| Work on two branches at once | Share memory across linked Git worktrees. An independent clone starts with its own history, even on the same machine. |
| Find two answers to the same question | Compare conflicting values recorded under one decision key. Keep one and archive the alternatives without losing revisions. |
| Hit a familiar error | Search for the solution that worked in this project. |
| Need a smaller context | Limit the response size and inspect estimated savings from local usage counters. |

The CLI, dashboard and MCP server share a local SQLite database. You choose what to save. There is no background chat scraping, hosted memory service or required embedding API.

## Discover an existing project

**Source preview only.** Git Intelligence is available on `main` and is absent from PyPI 0.1.0rc1.

Imagine opening an unfamiliar repository with no saved decisions. Redis appears in an old commit. A later commit removes it. Does the team prohibit Redis? The timeline can show both changes and check the current manifest. If nobody documented the reason, the answer stays **Reason unknown**.

From the target Git worktree, use the source checkout in a separate directory. Replace `/path/to/AgentMemory` with its absolute path.

```sh
uv run --project /path/to/AgentMemory agentmemory git scan --dry-run
uv run --project /path/to/AgentMemory agentmemory git scan --limit 200
uv run --project /path/to/AgentMemory agentmemory git findings --kind dependency
uv run --project /path/to/AgentMemory agentmemory dashboard
```

Open **Git Intelligence → Timeline**. Review the evidence before saving a decision. The default scan reads committed files at HEAD and stores derived observations locally. Use `agentmemory git clear` with the same installation and database to remove scans across linked worktrees. [Scope, privacy, review and benchmarks](docs/git-history-intelligence.md)

![Git Intelligence timeline showing a Redis addition and a subsequent revert with an unknown reason](docs/assets/git-intelligence.png)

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
