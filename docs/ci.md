# CI and clean installation checks

The CI workflow runs the core test suite and a clean Codex setup on Windows, Linux, and macOS with Python 3.12. It runs on pull requests and pushes to `main`. The workflow uses the committed dependency lockfile and requires no agent accounts or model downloads for the core job.

The clean setup check builds a fresh runtime-only virtual environment from the source checkout. It registers AgentMemory in a temporary Git worktree, repeats setup, and runs `doctor --mcp` as a separate command. It verifies the thirteen MCP tools, the bound worktree and database paths, and that Git ignores the unchanged project-local configuration. The check uses a temporary database path and asserts setup did not create it.

Run the core CI checks locally from the repository root:

```text
uv sync --locked --python 3.12
uv run --locked --offline --no-sync pytest -q -rs
uv run --locked --offline --no-sync python scripts/check_clean_install.py
```

The clean setup check reuses the uv package cache populated by the first command and installs no development dependencies into its temporary environment. The real-model test is expected to skip in the core suite. The `--offline` flag applies to uv package operations.

To test the real embedding model on Linux, start the CI workflow manually with the `semantic` input enabled. That job installs the optional dependencies, downloads the pinned model once, then runs the semantic and MCP tests. [Running workflows manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) · [Using uv in GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)
