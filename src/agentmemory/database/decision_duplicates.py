import json
import sqlite3

from ..conflicts import DecisionPosition
from ..evidence import DecisionEvidence


def find_exact_active_decision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    title: str,
    body: str,
    evidence: DecisionEvidence | None,
    position: DecisionPosition | None,
) -> int | None:
    rows = connection.execute(
        """
        SELECT d.id, e.sources FROM decisions AS d
        LEFT JOIN decision_evidence AS e
          ON e.project_id = d.project_id AND e.decision_id = d.id AND e.revision_number = 0
        LEFT JOIN decision_positions AS p
          ON p.project_id = d.project_id AND p.decision_id = d.id AND p.revision_number = 0
        WHERE d.project_id = ? AND d.title = ? AND d.body = ?
          AND e.git_commit IS ? AND p.decision_key IS ? AND p.decision_value IS ?
          AND NOT EXISTS (
              SELECT 1 FROM decision_archives AS a
              WHERE a.project_id = d.project_id AND a.decision_id = d.id
          )
        ORDER BY d.id
        """,
        (project_id, title, body, evidence.commit if evidence else None,
         position.key if position else None, position.value if position else None),
    )
    files = sorted(evidence.files) if evidence else None
    for decision_id, sources in rows:
        # Older captures store paths in the order supplied by the caller.
        stored_files = sorted(map(tuple, json.loads(sources))) if sources is not None else None
        if stored_files == files:
            return decision_id
    return None
