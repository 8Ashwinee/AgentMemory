# Codex source preview release checklist

- [ ] Verify the Windows, Linux and macOS CI jobs on the same candidate commit.
- [ ] In an authenticated local Codex session, start in a temporary Git project with only the AgentMemory repository link. Record the Codex version, OS, tested AgentMemory revision and time to first handoff.
- [ ] Store a synthetic decision and checkpoint. In a fresh session, read the decision and resume the checkpoint. Confirm a separate clone cannot retrieve them. Use this fixture for the preview demo.
- [ ] Build the wheel and source archive from the candidate commit. Install each in a fresh Python 3.12 environment outside the source tree and verify both CLI entry points, database operations and the local MCP handshake.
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
