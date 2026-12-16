"""Match net path changes to active evidence, independently of freshness."""
import json

from .cache import exists


def affected(db, project, paths):
    if not paths or not exists(db, "decision_evidence"):
        return []
    rows = db.execute("""
        SELECT e.decision_id, e.sources FROM decision_evidence e
        JOIN decisions d ON e.project_id=d.project_id AND e.decision_id=d.id
        WHERE e.project_id=? AND e.revision_number=0 AND NOT EXISTS (
            SELECT 1 FROM decision_archives a
            WHERE a.project_id=e.project_id AND a.decision_id=e.decision_id)
        ORDER BY e.decision_id
    """, (project,))
    return [key for key, sources in rows if any(p in paths for p, _ in json.loads(sources))]
