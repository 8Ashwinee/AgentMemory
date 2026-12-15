# Security policy

AgentMemory is preparing a source preview. Security fixes target the current development branch. No long-term support branch exists yet.

## Reporting a vulnerability

Use the repository Security tab to submit a private vulnerability report if available. Otherwise request a private contact from the maintainer without posting exploit details, private data or credentials. Include the revision, OS, affected component, impact and a minimal synthetic reproduction. Allow time to reproduce the issue and coordinate disclosure.

## Trust boundaries

- Project IDs separate normal application operations. Processes with filesystem access can read or change local data. Protect the OS account, data directory and backups.
- Memory, usage reports, settings and plugin copies are stored locally. SQLite files and exports are plaintext. Backups can retain records after deletion.
- Treat decisions, agent output and imported templates as untrusted content. Secret detection covers selected patterns and can miss credentials. Rotate any exposed credential.
- Keep the loopback dashboard link private. It contains a session token. Close the server when finished. Browser address sharing may expose search terms if explicitly enabled.
- Inspect agent configuration and installation commands. Only register trusted worktrees. Provider clients can send retrieved content to their configured models.
- Use the pinned local model setup for optional semantic search. Review dependency and model downloads before using restricted networks.

See the [recovery guide](docs/database-backup.md) and [uninstall guide](docs/uninstall.md).
