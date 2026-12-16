"""Format cited file history for review reports."""


def history(rows, paths):
    removals = {}
    returns = {}
    for event in reversed(rows):
        if event["kind"] != "dependency" or event["path"] not in paths:
            continue
        key = event["path"], event["dependency"]
        if event["title"].startswith("Removed "):
            removals[key] = event["commit"]
        elif key in removals:
            returns[event["id"]] = removals.pop(key)
    for r in rows:
        if r["path"] not in paths and r.get("previous") not in paths:
            continue
        if "date" in r:
            item = {
                k: r[k]
                for k in (
                    "id",
                    "kind",
                    "path",
                    "previous",
                    "commit",
                    "title",
                    "subject",
                    "target",
                    "reason",
                    "date",
                    "basis",
                    "inverse_in_scope",
                )
                if k in r
            }
            if r["review"] == "pending" and r["kind"] in ("revert", "dependency", "fix", "inverse"):
                item["candidate"] = True
            if r["id"] in returns:
                item["possible_reintroduction_after"] = returns[r["id"]]
            yield item
