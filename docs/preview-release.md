# Release evidence and host checks

## Published RC2

[GitHub pre-release](https://github.com/emirhannavdar/AgentMemory/releases/tag/v0.1.0rc2) · [PyPI](https://pypi.org/project/agentmemory-local/0.1.0rc2/) · [Release runbook](publishing.md)

The release uses commit [05987a2](https://github.com/emirhannavdar/AgentMemory/commit/05987a25f48d8b007e9a3efa2f20ec8cf748dc1b). Compare downloads with the SHA-256 values below.

| File | SHA-256 |
| --- | --- |
| `agentmemory_local-0.1.0rc2-py3-none-any.whl` | `1262ec2dc635b3ccf59701c3efc0286205c4fa60331b53912c97cc5fe4b1b6e5` |
| `agentmemory_local-0.1.0rc2.tar.gz` | `71c63b727e0c0df826f18e2bdd478ec9263d25867dee5650792770b793c105fc` |

- [x] [Validate one pair on Windows, Linux and macOS](https://github.com/emirhannavdar/AgentMemory/actions/runs/49728251857).
- [x] Verify the [TestPyPI rehearsal](https://github.com/emirhannavdar/AgentMemory/actions/runs/49729226895) and [production upload](https://github.com/emirhannavdar/AgentMemory/actions/runs/49729785261).
- [x] Check the installed CLI, dashboard assets, Git tools, MCP checkpoint and resume with local test clients.
- [ ] Repeat the authenticated Codex handoff on RC2. Live Claude Code and Cursor handoffs also remain open.

## Earlier preview checklist

The following evidence belongs to earlier revisions and does not certify the current candidate.

- [ ] Verify the Windows, Linux and macOS core CI jobs on the same candidate commit. [Candidate `3ea03f3` CI run](https://github.com/emirhannavdar/AgentMemory/actions/runs/49477864578)
- [ ] In an authenticated local Codex session, start in a temporary Git project with only the AgentMemory repository link. Record the Codex version, OS, tested AgentMemory revision and time to first handoff.
- [x] Demonstrate a decision and checkpoint across fresh Codex processes and verify independent clone isolation. [Animated walkthrough](assets/codex-handoff.gif) · [Video](assets/codex-handoff.mp4)
- [x] Build and inspect the corrected wheel and source archive and verify clean CLI and MCP installations on all three platforms. [Candidate package results](#isolated-mcp-release-candidate)
- [ ] Check the [installation guide](agent-setup.md), [local diagnostics](diagnostics.md), [contribution guide](../CONTRIBUTING.md) and [removal guide](uninstall.md). Describe hosted CI coverage separately from live coding-agent validation. Claude Code support stays pending until an authenticated handoff passes.
- [x] Review runtime dependencies and inspect both distribution formats for private data and unexpected files. [Candidate review](#manual-security-and-package-review)
- [x] Isolate MCP imports in setup and diagnostics and test migration of existing registrations. [Windows verification](#isolated-startup-verification)
- [ ] Publish the GitHub source preview after maintainer approval. Use the tested revision and list the environments validated by the live Codex handoff.

PyPI distribution is a later step. Confirm the exact distribution name, rehearse the upload on TestPyPI and configure Trusted Publishing before an approved production upload. [TestPyPI guide](https://packaging.python.org/en/latest/guides/using-testpypi/) · [Trusted Publishing](https://docs.pypi.org/trusted-publishers/)

## Isolated MCP release candidate

On 2026-12-15, built AgentMemory 0.1.0 from Git archive `3ea03f3cd375fd7a1cf248286cb7137d5ab3cb01` with LF line endings and Python 3.12.15. Use the pair in `dist/codex-preview-3ea03f3-lf/` for further verification.

| Artifact | SHA-256 |
| --- | --- |
| `agentmemory_local-0.1.0-py3-none-any.whl` | `8c140dc5e63a3a9fed0bb1489131745139d5d27a0d3dfd101ee9870aea40a03d` |
| `agentmemory_local-0.1.0.tar.gz` | `d38e9a672a93da488b4b59dc77445a55c3fea7196f57ae519a03a03aa062ba13` |

Windows 11 and Ubuntu on WSL2 tested this exact pair. The [macOS build and package checks](https://github.com/emirhannavdar/AgentMemory/actions/runs/49477953087/job/152314067236) independently reproduced both digests on Darwin 25.6.0. Each format passed a separate clean install, dependency checks, both entry points, CLI add/get, five-tool doctor, MCP get/search and checkpoint/resume with MCP 2.3.0.

The independent Windows build in `dist/codex-preview-3ea03f3-windows/` also passed. Its source archive matched exactly. Its wheel SHA-256 was `25ec6bd52bebd73ebac1278f4e089b58c39970f00362b258392fe3623cea7312`. Only the ZIP creator system differed (Windows 0, Unix 3). All 40 member names and payloads matched, including `RECORD`. Checked both local builds against Git blobs, verified wheel record sizes and hashes and confirmed the expected 110 source archive entries.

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

## Manual security and package review

On 2026-12-15, reviewed `8995ebe` (0.1.0) on Windows with Python 3.12.15. **Hold the preview** until the MCP launch issue below is resolved. These results apply to the four SHA-256 digests recorded above.

### MCP startup finding

Both diagnostic paths launch Python with the target worktree as the current directory. Setup also registers `python -m agentmemory.mcp_server` with the client. In an empty temporary directory, `python -m site` placed that directory first in the import search path, ahead of the installed package. Project code could therefore run with the user's permissions during diagnostics or when a client starts the server from that project. The server's project checks happen after imports.

In the same environment, `python -I -m site` excluded the target directory and `python -I -m agentmemory.mcp_server --help` succeeded. Verify isolated startup through both diagnostic implementations and the registered client, including upgrades from existing registrations. Repeat the package and handoff checks on the fixed revision.

### Isolated startup verification

The local fix uses the installation interpreter with `-I -m agentmemory.mcp_server`. Both the Windows pipe probe and SDK probe listed all five tools on Windows. Tests placed a conflicting module in the target project and checked the actual startup commands registered for Codex and Claude Code. Migration tests covered default and explicit databases, mismatched bindings and repeated setup. The Windows suite passed 78 tests with the optional local model test skipped. The earlier package hashes describe the pre-fix build.

### Dependency and runtime checks

- `uv lock --check` passed. `uv audit --system-certs --locked --no-dev` reported no known vulnerabilities or adverse statuses across 50 packages. All 53 external lock entries used PyPI and the listed distribution files carried SHA-256 hashes. Wheel installations can resolve different versions from the audited lock.
- The locked core uses MCP 2.3.0 for stdio, Pydantic 2.14.4 for validation and Typer 0.29.3 for the CLI. NumPy, ONNX Runtime and Tokenizers belong to the optional semantic extra. Explicit model setup downloads revision-specific files and checks their digests before use.
- Reviewed project binding across all five tools, secret checks before decision and checkpoint writes, bounded file evidence, client configuration writes and backup publication. Treat recalled content as untrusted. Secret detection is heuristic. SQLite files and snapshots rely on local access controls and contain plaintext.
- A fresh Git archive of the candidate passed 74 tests with `uv run --locked --offline pytest -q -rs`. The optional local model test was skipped because the fixture lacked model files.

### Archive inspection

Recomputed all four SHA-256 digests for the Windows and LF builds. Compared every shipped source file against the candidate Git blobs after normalizing CRLF to LF. Checked exact member names, duplicate paths, links, package metadata and UTF-8 contents.

| Format | Files per build | Contents and integrity |
| --- | ---: | --- |
| Wheel | 39 | 34 Python files, MIT license and four generated metadata files. Verified every payload size and SHA-256 in `RECORD` and both console entry points. |
| Source archive | 108 | 107 tracked files including `.gitignore`, tests, docs, scripts, benchmarks and `uv.lock`, plus `PKG-INFO`. Only the tracked CI workflow was omitted. |

Both formats matched the declared dependencies. No databases, backups, local client settings, models, caches, absolute user paths or unexpected files were found. The credential scan flagged only synthetic examples in `tests/test_secret_filter.py` in each source archive. Manual inspection confirmed their test purpose.

## Verify handoff without model usage

On Windows with Codex CLI `0.177.0-alpha.2.1` and candidate `3ea03f3`, the first recovery took 19.3 seconds including setup for both projects. A new Codex process recovered the SQLite decision and next step. Changing `storage.txt` withheld the decision body. An independent clone sharing the database could neither retrieve nor search the decision or resume the checkpoint. The 19.6-second animation illustrates these calls with synthetic data and edited timing. The authenticated install prompt remains a separate release check.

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
