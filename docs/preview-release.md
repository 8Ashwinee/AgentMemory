# Codex source preview release checklist

- [x] Verify the Windows, Linux and macOS CI jobs on the same candidate commit. [Candidate `8995ebe` CI run](https://github.com/emirhannavdar/AgentMemory/actions/runs/49294747246)
- [ ] In an authenticated local Codex session, start in a temporary Git project with only the AgentMemory repository link. Record the Codex version, OS, tested AgentMemory revision and time to first handoff.
- [ ] Store a synthetic decision and checkpoint. In a fresh session, read the decision and resume the checkpoint. Confirm a separate clone cannot retrieve them. Use this fixture for the preview demo.
- [x] Build the wheel and source archive from the candidate commit. Install each in a fresh Python 3.12 environment outside the source tree and verify both CLI entry points, database operations and the local MCP handshake. [Three-platform LF package results](#lf-release-candidate-build)
- [ ] Check the [installation guide](agent-setup.md), [local diagnostics](diagnostics.md), [contribution guide](../CONTRIBUTING.md) and [removal guide](uninstall.md). Describe hosted CI coverage separately from live coding-agent validation. Claude Code support stays pending until an authenticated handoff passes.
- [ ] Review runtime dependencies and confirm the distribution archives contain no databases, local client settings or model files.
- [ ] Publish the GitHub source preview after maintainer approval. Use the tested revision and list the environments validated by the live Codex handoff.

PyPI distribution is a later step. Confirm the exact distribution name, rehearse the upload on TestPyPI and configure Trusted Publishing before an approved production upload. [TestPyPI guide](https://packaging.python.org/en/latest/guides/using-testpypi/) · [Trusted Publishing](https://docs.pypi.org/trusted-publishers/)

## Build and inspect locally

```text
uv lock --check
uv build --no-sources
uv audit --locked --no-dev
```

Build with the version and revision you intend to release. Use separate Python 3.12 environments to install the wheel and source archive so a source checkout cannot mask a packaging issue. The dependency audit checks published advisories for the locked packages. It complements the manual review.

The working-tree build passed this archive and clean-install check on Windows. Both distributions exposed the CLI commands and completed a SQLite read/write round trip and the five-tool MCP diagnostic. The exact public index lookup for `agentmemory-local` returned HTTP 404 on 2026-12-14. Package-name eligibility still needs confirmation before upload. [PyPI package lookup](https://pypi.org/pypi/agentmemory-local/json)

### Candidate `8995ebe` artifacts

Built the source archive from the tracked files of `8995ebefa4c34ef3e56a0795c7874b0601036c94` and built the wheel from that archive with Python 3.12.15. The build outputs are local under `dist/codex-preview-8995ebe/`.

| Artifact | SHA-256 |
| --- | --- |
| `agentmemory_local-0.1.0-py3-none-any.whl` | `2bf1b341916c564dbef4d606e9cebbc8441e569b4de3cb2a74e03e21ab876a51` |
| `agentmemory_local-0.1.0.tar.gz` | `814c21978210fa97a709f16fb2ead8b674f02c60ceadd2cfba4c096bdf671cff` |

Use the smoke check to install each file into a separate Python 3.12 environment outside the source checkout. It checks archive contents, both installed entry points, `doctor --mcp`, CLI decision creation and retrieval, and MCP read, search and checkpoint resume through the installed server executable.

```text
python scripts/check_release_artifacts.py dist/codex-preview-8995ebe/agentmemory_local-0.1.0-py3-none-any.whl dist/codex-preview-8995ebe/agentmemory_local-0.1.0.tar.gz --python 3.12.15
```

The [hosted CI run](https://github.com/emirhannavdar/AgentMemory/actions/runs/49294747246) passed the core suite and clean source setup for the same revision on Windows, Linux and macOS. The macOS job ran 74 tests with one optional model test skipped and verified all five MCP tools from the source checkout.

To repeat the [macOS release artifacts workflow](../.github/workflows/macos-release-artifacts.yml), open **Actions → macOS release artifacts → Run workflow**. Enter `8995ebefa4c34ef3e56a0795c7874b0601036c94` as `candidate_ref` to rebuild this candidate on the macOS runner. Leave the field blank to build the selected workflow revision. The job installs each package into a separate Python environment and logs the candidate commit and both SHA-256 digests. [GitHub manual workflow runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

In an Ubuntu/WSL2 rehearsal, both workflow steps passed and both packages built from `8995ebe` passed the smoke checks. Their digests differed from the Windows-built files above.

| Environment | Wheel | Source archive |
| --- | --- | --- |
| Windows 11, Python 3.12.15 | Passed | Passed |
| Ubuntu 26.04 under WSL2, Python 3.12.15 | Passed | Passed |
| macOS | LF package tested below | LF package tested below |

The four artifact installations passed dependency consistency checks and all CLI and MCP smoke checks. The installed MCP executable negotiated protocol `2026-07-28` in both environments. The Windows `doctor` uses its separate compatibility probe.

### LF release candidate build

The Windows and Ubuntu builds have the same archive member names. After normalizing CRLF to LF, the only remaining member content difference is the wheel's `RECORD`, which stores hashes of its files. To make the test inputs consistent, the Linux-built LF pair was retained under `dist/codex-preview-8995ebe-lf/`. Both of these exact files passed the clean install and MCP smoke checks on Windows 11 and Ubuntu 26.04 under WSL2.

| Artifact | SHA-256 |
| --- | --- |
| `agentmemory_local-0.1.0-py3-none-any.whl` | `e77c2005d22513209fb264a362772deaed42abb9cf3b981e881a80ae6c5eedf8` |
| `agentmemory_local-0.1.0.tar.gz` | `1b198ece009f5a8031e01eb83cd0dfb9f1d35aef6738cf3122fc98838ecdbb6a` |

The source archive rebuilt on Windows with `git -c core.autocrlf=false -c core.eol=lf archive` matched the Linux source archive byte for byte. The Windows-built LF wheel had a different archive digest.

The [macOS ARM64 workflow](https://github.com/emirhannavdar/AgentMemory/actions/runs/49298020025/job/151693259818) built `8995ebe` and produced both LF digests above. Each artifact passed a clean Python 3.12.15 installation, both CLI entry points, decision add/get, `doctor --mcp`, and MCP get/search and checkpoint/resume. The installed MCP executable negotiated protocol `2026-07-28`. The [first job](https://github.com/emirhannavdar/AgentMemory/actions/runs/49298020025/job/151682526472) never acquired a hosted runner. Attempt two passed, confirming the same LF package pair on Windows, Linux/WSL2, and macOS ARM64.

On 2026-12-14, `uv lock --check` passed on the candidate. `uv audit --locked --no-dev` reported no known vulnerabilities or adverse project statuses in the 50 packages it audited.

## Verify handoff without model usage

With the locked environment and a local Codex CLI that supports App Server MCP tool calls, run:

```text
uv run --locked --offline --no-sync python scripts/check_codex_handoff.py
```

The script uses temporary worktrees, a temporary database and isolated Codex settings. It sends MCP tool calls directly through two fresh Codex processes, checks that changed Git evidence withholds the decision body, and verifies that a third process bound to an independent clone cannot read or resume the original memory. It starts no model turns. [Codex App Server](https://learn.chatgpt.com/docs/app-server)

On Windows with Codex CLI `0.177.0-alpha.2.1` and AgentMemory based on `a7378aa`, the fresh-process handoff passed in 21.4 and 28.2 seconds in two runs, including setup of both project registrations. All checks used synthetic data. The authenticated, repository-link agent interaction in the release checklist remains a separate check.

## Authenticated Windows preview attempt

Tested the public revision `98b4278` on Windows with Codex CLI `0.177.0-alpha.2.1`, Python 3.12.15, a temporary Git project, isolated Codex settings and a fresh installation environment. A bare repository URL made Codex open the repository and ask what to do. An explicit install request let it clone the source and install the locked dependencies. The Windows workspace-write sandbox denied the subprocess pipe used by the MCP startup check and blocked writes to the project registration and Git's local ignore file.

In the local terminal, the agent's checkout passed `setup --client codex` and `doctor --mcp` against the same target project, including all five tools. A separate clean installation reproduced those checks. Its saved registration pointed to the test checkout and database, and Git ignored the local configuration. Two fresh authenticated `codex exec` sessions used that AgentMemory MCP server. The first saved a decision and checkpoint. The second used `memory_get`, `memory_search` and `session_resume` and recovered the decision body, checkpoint objective and next action, and linked decision ID.

The authenticated handoff passed with the verified registration. That run left agent-driven setup pending. The installation guide now includes a one-line prompt that states the install action.

## Windows setup with command approval

Retested the local candidate on Windows with Codex CLI `0.177.0-alpha.2.1`. The Windows diagnostic uses standard subprocess pipes for a real MCP initialize and tool-list exchange. Under the workspace-write sandbox, Codex installed the locked environment and `doctor --mcp` passed with all five tools. The initial setup was denied access to the protected project configuration.

With Codex's **Approve for me** mode, Codex retried the one setup command through its approval flow. The retry exited successfully and created the target project's `.codex/config.toml`. Git ignored the file through `.git/info/exclude`. A fresh Codex session passed `doctor --mcp` and called `memory_search` through the registered server, which returned an empty list while the test database remained absent. Both the checkout and the approval settings were temporary. A separate MXC run with a scoped permission profile timed out during MCP handshake. The validated Windows path used the unelevated workspace sandbox with command-level review. [Codex automatic review](https://learn.chatgpt.com/docs/sandboxing/auto-review)
