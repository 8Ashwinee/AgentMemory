"""Keep count and omission signals before optional path details."""
def shorten_changes(result, fits):
    if not result.changes:
        return
    data = result.changes.copy()
    result.changes = data
    for field in ("items", "affected_decision_ids"):
        rows = list(data.get(field, []))
        while rows and not fits():
            rows.pop()
            data.update({field: rows}, truncated=True)
    if not fits():
        result.changes = {"state": data["state"], "truncated": True}
