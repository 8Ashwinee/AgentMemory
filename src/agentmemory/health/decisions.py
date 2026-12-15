from collections import defaultdict

from ..conflicts import active_positions
from ..evidence import current_checkout, review_reasons
from ..priority import priorities
from ..project import ProjectResolutionError
from ..storage import _CURRENT_REVISION, get_decision_evidence


def decisions(connection, project, tables, directory):
    archived = set()
    if "decision_archives" in tables:
        archived = {row[0] for row in connection.execute(
            "SELECT decision_id FROM decision_archives WHERE project_id = ?", (project,)
        )}
    positions = dict(active_positions(connection, project))
    scores = priorities(connection, project)
    topics = defaultdict(set)
    items = []
    checkout = None
    if "decision_evidence" in tables and connection.execute(
        "SELECT 1 FROM decision_evidence WHERE project_id = ? AND revision_number = 0", (project,)
    ).fetchone():
        try:
            checkout = current_checkout(directory)
        except ProjectResolutionError:
            pass
    revision_sql = _CURRENT_REVISION if "decision_revisions" in tables else "1"
    for decision_id, title, body, revision in connection.execute(
        f"SELECT d.id, d.title, d.body, {revision_sql} FROM decisions AS d "
        "WHERE d.project_id = ? ORDER BY d.id DESC", (project,)
    ):
        position = positions.get(decision_id)
        evidence = get_decision_evidence(connection, project, decision_id)
        reasons = []
        if evidence and decision_id not in archived:
            try:
                reasons = review_reasons(checkout, evidence) if checkout else ["Checkout unavailable."]
            except ProjectResolutionError:
                reasons = ["Git evidence could not be verified."]
        if position and not reasons:
            topics[position.key].add(position.value)
        items.append(dict(
            priority=scores[decision_id],
            id=str(decision_id), title=title, body=body, revision=revision, archived=decision_id in archived,
            key=position.key if position else None, value=position.value if position else None,
            commit=evidence.commit if evidence else None, reasons=reasons,
            files=[path for path, _ in evidence.files] if evidence else [],
        ))
    for item in items:
        item["conflict"] = not item["reasons"] and len(topics.get(item["key"], ())) > 1
    return items
