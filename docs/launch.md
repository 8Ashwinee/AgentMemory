# AgentMemory RC2 launch kit

[Published announcement](https://github.com/emirhannavdar/AgentMemory/discussions/52) · [PyPI](https://pypi.org/project/agentmemory-local/0.1.0rc2/) · [Release](https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.1.0rc2)

Only the GitHub announcement is public. The following English drafts and editorial notes are for the maintainer. Review platform rules again before posting. Use the current pinned threads. Avoid duplicate submissions and requests for votes. Wait for the updated README to land before linking to the walkthrough.

## GitHub About

**Description**

Local project memory for coding agents. Trace dependencies to Git commits, review decisions against source files and resume work through MCP and SQLite.

**Website** — https://pypi.org/project/agentmemory-local/

**Topics**

```text
agent-memory coding-agents developer-tools mcp mcp-server model-context-protocol local-first sqlite fts5 python git-history git-worktree codex claude-code cursor semantic-search
```

[Vector mark](../src/agentmemory/dashboard/mark.svg) · [Logo](assets/logo.png) · [Banner](assets/banner.png) · [Social preview](assets/social-preview.png) · [GIF](assets/git-intelligence.gif) · [Video](assets/git-intelligence.mp4)

Video description for accessibility — A reviewer scans a three-commit Python project, follows a Redis dependency from addition to removal, inspects the removal and saves a new SQLite decision. The original reason remains unknown.

## Show HN

**Author brief only.** [HN guidelines](https://news.ycombinator.com/newsguidelines.html) exclude generated and AI-edited text. Write your own title and first comment from scratch. Check the [Show HN guidelines](https://news.ycombinator.com/showhn.html) and use the Show HN prefix.

- Submit the repository URL so readers can run the project without creating an account.
- Describe a real incident that motivated the project in your own words. Identify the Redis scenario as a fixture.
- Explain the choice to keep findings separate from accepted decisions. Include a concrete limitation such as incomplete manifest coverage.
- Be available to answer technical questions. Do not solicit upvotes.

## r/LocalLLaMA

Use the [current Project Showcase thread](https://www.reddit.com/r/LocalLLaMA/) after checking [its format](https://www.reddit.com/r/LocalLLaMA/comments/1ygs31b/biweekly_megathread_project_showcase/). Confirm account eligibility under the [community rules](https://www.reddit.com/r/LocalLLaMA/about/rules).

> I maintain AgentMemory, an MIT-licensed local memory tool for coding agents. The part I’d like feedback on is what to give a model before it has any chat history.
>
> In a test repository, a Python manifest adds Redis and then reverts it. A text search can find both mentions. The Git scan also checks the current manifest and attaches the relevant commits. The reason for the revert stays unknown. A reviewer decides what to remember.
>
> The scan works without an embedding model or an API key. Findings live in SQLite. Your client controls which model sees the returned context. RC2 passed clean wheel and source installs on Windows, Linux and macOS.
>
> If you use a local model with MCP, which evidence would you keep first in a small context window?
>
> https://github.com/emirhannavdar/AgentMemory

## r/Python

Use the latest [Showcase Thread](https://www.reddit.com/r/Python/). Check the [thread instructions](https://www.reddit.com/r/Python/comments/1yctf4f/showcase_thread/) and [rules](https://www.reddit.com/r/Python/about/rules).

> **What my project does** — I maintain AgentMemory, a Python 3.12+ CLI and MCP server. It inspects Git objects and Python manifests, stores observations locally, and lets a reviewer turn one into a decision with evidence.
>
> **Target audience** — Developers who switch between worktrees or coding sessions. RC2 is a preview.
>
> **Comparison** — A Git log shows when a file changed. The tool connects the dependency change to the current manifest and keeps reviewed decisions available across sessions. Dynamic dependencies are a limitation.
>
> **Try it** — Install with `uv tool install agentmemory-local==0.1.0rc2`. In a disposable repo with commits, run `agentmemory git scan` and `agentmemory git findings --kind dependency`.
>
> I’d like examples of valid Python manifests that are easy to misread. A tiny synthetic example is enough.
>
> https://github.com/emirhannavdar/AgentMemory

## r/ClaudeAI

**Hold for eligibility.** The [project hub](https://www.reddit.com/r/ClaudeAI/comments/1yj2bcz/claude_project_showcase_discussion_hub_updated_on/) specifically addresses projects built using Claude. A compatible configuration alone does not establish that. Use the following only if moderators allow a client-testing request in an appropriate thread under the [current rules](https://www.reddit.com/r/ClaudeAI/about/rules).

> I maintain AgentMemory and would like to check one Claude Code integration detail. Local registration and an MCP handshake passed. An authenticated Claude Code handoff on RC2 is still unverified.
>
> In a disposable worktree, can a second Claude Code session read the checkpoint ID from the first and recover its next step? If you try this, please report only your OS, client version and whether the tools appeared after restarting. Please omit your config, paths, tokens and real session content.
>
> https://github.com/emirhannavdar/AgentMemory/discussions/52

## LinkedIn

Use the [21-second video](assets/git-intelligence.mp4) and review the [professional community policies](https://www.linkedin.com/legal/professional-community-policies).

> A commit says “Revert.” Your coding agent says “The team decided against Redis.” Where did that second claim come from?
>
> In a small Python project, I can show when Redis was added, when it was removed and what the manifest says today. The commit never says why.
>
> That gap shaped AgentMemory RC2. The project stores Git observations locally. A developer can review them and save a decision for a future coding session. In the demo, choosing SQLite is a new decision.
>
> The MIT-licensed preview is on PyPI. What evidence would you want an agent to show before it recommends bringing a dependency back?
>
> https://github.com/emirhannavdar/AgentMemory
>
> #OpenSource #Python #DeveloperTools

## X

One original post, with the video if useful. Check [X authenticity rules](https://help.x.com/en/rules-and-policies/authenticity).

> Git shows Redis was added and reverted. Why? The commit never says. AgentMemory RC2 lets a coding agent cite the changes and leaves the decision to you. Local SQLite, MCP, MIT. Try it in a test repo. https://github.com/emirhannavdar/AgentMemory

## DEV Community

**Educational draft.** Follow the [AI guidelines](https://dev.to/guidelines-for-ai-assisted-articles-on-dev). Verify every claim, add personal experience and use the appropriate AI disclosure. Keep this article free of product promotion.

### When a Git revert leaves a question unanswered

*Disclosure — This draft was prepared with AI assistance. The example uses a disposable Python repository.*

Suppose a teammate asks whether a project can use Redis. You search the history of `pyproject.toml` and find a commit adding the dependency. The next commit undoes it. What exactly can you tell your teammate?

#### Start with the bytes

In a test repository where the latest commit reverts a dependency addition, compare these commands.

```sh
git log -3 --format="%h %s" -- pyproject.toml
git diff HEAD~1 HEAD -- pyproject.toml
git show HEAD:pyproject.toml
```

The log shows the sequence. The diff shows which declaration changed. The final command reads the committed manifest even if your editor has unsaved changes. In this example the dependency list at HEAD is empty.

#### Check the current declaration

Python 3.12 includes a TOML parser. Read the committed bytes directly so an uncommitted edit cannot change the answer.

```python
import subprocess
import tomllib

raw = subprocess.check_output(["git", "show", "HEAD:pyproject.toml"])
project = tomllib.loads(raw.decode("utf-8")).get("project", {})
print(project.get("dependencies"))
```

For this fixture the output is `[]`. A missing key would produce `None`. That distinction matters for dynamically supplied dependencies. Neither result rules out an optional group, a different package in a monorepo, or an indirect dependency.

#### Separate history from policy

Record the relevant file, commit and change. Then ask whether the author supplied a reason. A generated revert message identifies the change being undone. It cannot tell you whether the team hit an outage, rejected the architecture or simply postponed the work.

A useful handoff can be three sentences. “Redis was removed from the manifest in the revert. The message gives no reason. Check with the owner before bringing it back.” If the owner chooses SQLite today, date that decision today.

## Candidate issues for maintainer review

These are local drafts. Check the live tracker again before opening them.

### Dashboard — explain staged additions in Compare tracked edits

Suggested labels — bug, good first issue

In RC2 the help text in `discovery.js` says new paths outside HEAD are omitted. The preview now reads newly staged additions from the index. This can lead a reviewer to assume a later working-copy edit is already staged.

- [ ] State that existing tracked files use working bytes, new staged files use the index and untracked files stay out.
- [ ] In a disposable repo, stage a Python module importing Redis and change its import to SQLite without staging again. The preview should show Redis and the corrected explanation.
- [ ] Add a browser regression test and confirm that refreshing the saved scan never stores the temporary result.

### Git Intelligence — show the linked revert when reviewing a removal

Suggested labels — enhancement, help wanted

In the Redis walkthrough, the removal and the revert share a commit. Opening the removal alone leaves the reviewer to locate the corresponding revert manually.

- [ ] Provide a keyboard-accessible link from a removal to a revert in the same saved scan and commit. Distinguish commit association from proof that the revert caused every edit.
- [ ] Display the recorded reason exactly as reported, including the unknown state. If no associated record is available, leave the removal usable on its own.
- [ ] Test the demo history and a normal removal without a revert. Keep the interaction read-only and confined to the active worktree.

## Follow-up

Record independent installation reports, reproducible issues and first external PRs separately from stars and forks. At seven and thirty days, review replies to the announcement and note the most common point of friction. Do not collect telemetry from installations.
