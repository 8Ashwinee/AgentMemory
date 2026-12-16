"""Fixed guidance only. Never turn commit subjects into instructions."""


def annotate(rows):
    for row in rows:
        kind = row["kind"]
        if kind == "decision":
            row["check"] = (
                "Revalidate evidence before relying on this decision."
                if row["status"] == "needs_review"
                else "Check compatibility with this decision."
            )
        elif kind in ("revert", "inverse"):
            row["check"] = "Review both commits before reintroducing this change."
        elif kind == "related_test":
            row["check"] = "Inspect test coverage. Test execution is unverified."
        elif kind == "error":
            row["check"] = "Check whether the previous failure can recur."
