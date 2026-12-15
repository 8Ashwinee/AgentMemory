# AgentMemory launch kit

Drafts for maintainer review. The public preview is 0.1.0rc1. The redesigned dashboard screenshots show the development version. Use those images with that label until a package includes the redesign.

## GitHub About

**Description**

Local project memory for coding agents. Resume sessions, check decisions against Git evidence and share context across worktrees with SQLite and MCP.

**Website**

[PyPI package](https://pypi.org/project/agentmemory-local/)

**Topics**

```text
agent-memory coding-agents developer-tools mcp mcp-server model-context-protocol local-first sqlite fts5 python git-worktree codex claude-code cursor semantic-search
```

**Media**

[Vector mark](../src/agentmemory/dashboard/mark.svg) · [Square logo](assets/logo.png) · [Banner](assets/banner.png) · [Social preview](assets/social-preview.png) · [Recorded walkthrough](assets/handoff.gif)

## Show HN

**Show HN: AgentMemory – Local memory that checks decisions against Git files**

I built AgentMemory after running into a problem with coding sessions. Remembering a decision is useful until a later change makes the decision questionable.

For example, I can save “Cache permissions per request” with auth.py as evidence. When that file changes, the next MCP lookup returns a review flag and withholds the old decision text. A comment edit can trigger the same check as a behavior change. I chose a conservative signal and left the judgment to the developer.

The store is local SQLite. Linked Git worktrees share it, and separate clones have independent histories. You can try the CLI without signing up for a service.

I’d especially like feedback on noisy review flags. What change would you want an agent to ignore?

https://github.com/emirhannavdar/AgentMemory

## Developer community post

**How do you keep an agent from acting on an outdated decision?**

I maintain AgentMemory, a Python project that saves explicit decisions, fixes and session checkpoints. The first public preview is on PyPI.

The smallest test is to attach a file to a decision, edit that file, and resume a checkpoint in another session. AgentMemory reports what needs review. The checkpoint keeps the next step visible.

I’ve tested the live Codex handoff on Windows. Claude Code and Cursor configuration paths are in place, and I’m looking for people to try the full handoff in those clients. A report with the client version, OS and a tiny example would be useful. Please leave private repository data out.

https://github.com/emirhannavdar/AgentMemory

## LinkedIn

A coding agent can remember exactly what you said last week and still give you the wrong advice today.

I released the first preview of AgentMemory, an open-source project that connects saved decisions to the code behind them. When a supporting file changes, the next session gets a reason to review that decision.

Project memory lives in local SQLite. Linked worktrees share it. A separate clone starts fresh.

I’m looking for developers who switch between sessions or worktrees. Which piece of context do you find yourself explaining twice?

Try the preview on Python 3.12+ with `uv tool install agentmemory-local==0.1.0rc1`.

https://github.com/emirhannavdar/AgentMemory

#OpenSource #Python #DeveloperTools

## Short post

What happens when your agent remembers a decision but the file behind it changed? AgentMemory flags it for review. Local SQLite, Git evidence and MCP checkpoints. First Python preview available.

https://github.com/emirhannavdar/AgentMemory
