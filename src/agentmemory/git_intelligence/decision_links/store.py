"""Keep explicit links through scan refreshes and freeze them on decision edits."""


def initialize(db):
    for table, value in (
        ("decision_commit_links", "commit_id TEXT"),
        ("decision_error_links", "error_id INTEGER"),
    ):
        key = value.split()[0]
        db.execute(f"""CREATE TABLE IF NOT EXISTS {table} (
            project TEXT NOT NULL, decision_id INTEGER NOT NULL, revision INTEGER NOT NULL,
            {value} NOT NULL, pending INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(project, decision_id, revision, {key}))""")
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS {table}_purge AFTER DELETE ON decisions
            BEGIN DELETE FROM {table} WHERE project=OLD.project_id AND decision_id=OLD.id; END""")
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS {table}_revision AFTER INSERT ON decision_revisions
            BEGIN
            INSERT INTO {table} SELECT project,decision_id,NEW.revision_number,{key},pending
                FROM {table} WHERE project=NEW.project_id AND decision_id=NEW.decision_id AND revision=0;
            UPDATE {table} SET pending=1 WHERE project=NEW.project_id
                AND decision_id=NEW.decision_id AND revision=0;
            END""")
    db.execute("""CREATE TABLE IF NOT EXISTS error_file_links (
        project TEXT NOT NULL, error_id INTEGER NOT NULL, path TEXT NOT NULL,
        PRIMARY KEY(project,error_id,path))""")
    for table in ("error_file_links", "decision_error_links"):
        db.execute(f"""CREATE TRIGGER IF NOT EXISTS {table}_forget AFTER DELETE ON error_memory
            BEGIN DELETE FROM {table} WHERE project=OLD.project_id AND error_id=OLD.id; END""")
