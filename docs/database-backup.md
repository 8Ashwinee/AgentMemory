# Back up and restore the memory database

Use `backup` to take a snapshot of the entire shared SQLite database.

```powershell
uv run agentmemory backup --db .\memory.sqlite3 --output .\memory-backup.sqlite3
```

The backup contains all projects, including decision revisions, archives, Git and file evidence, session checkpoints, the FTS5 search index, and any cached decision vectors. The SQLite online backup API includes committed changes still in the write-ahead log (WAL) while the database is open. Keep the resulting backup file in a private location. Backups made before a purge can still contain the purged records. [SQLite Online Backup API](https://sqlite.org/backup.html)

Restore to a new file, then point the CLI or MCP server at that file.

```powershell
uv run agentmemory restore --from .\memory-backup.sqlite3 --db .\restored.sqlite3
uv run agentmemory search --db .\restored.sqlite3 --project project-a --query SQLite
```

Both commands use `AGENTMEMORY_DB` or the standard database path when `--db` is omitted. For `backup`, that path is the source. For `restore`, it is the destination. Choose a destination whose parent directory already exists on a filesystem that supports hard links. Both commands check SQLite integrity and foreign keys before publishing the copy and refuse to overwrite an existing destination.

Restoring preserves Git project registrations as saved. Automatic project lookup still depends on the original Git directory path and filesystem identity. Copying the database to a different machine or opening a different clone does not rebind those registrations.
