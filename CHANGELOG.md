# Changelog

## Unreleased — v0.1.0rc1

First Codex release candidate. The package version is 0.1.0rc1.

- Share decisions, revision history, Git evidence, checkpoints and error solutions across local coding sessions through seven MCP tools.
- Search with SQLite FTS5 or optional local semantic and hybrid retrieval. Review response bytes and estimated token savings.
- Review conflicts, archive suggestions, storage, preferences and automatic project backups in a local browser.
- Run read-only memory health checks in the dashboard and CLI. Use JSON for automation.
- Import version 2 TOML templates and custom health rules. Version 1 export templates remain available by explicit path.

### Upgrade and recovery

Back up the shared database before upgrading. Restart the dashboard and MCP servers after updating the checkout and running `uv sync --locked`. Existing decisions with unknown ages stay outside automatic archiving. New schedules, startup archiving and installed plugins require explicit activation. Restore to a new file before switching clients.

### Preview limitations

Live Codex handoff evidence covers earlier Windows checks. Track authenticated agent tests, hosted platform validation and publication separately in the release report.
