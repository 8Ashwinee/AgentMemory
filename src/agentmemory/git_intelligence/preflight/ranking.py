"""Preserve full citations and count every omitted record."""

import json

from ..._mcp.context_budget import measurement


def priority(row):
    if row["kind"] == "risk":
        return {"high": -4, "unknown": -3, "medium": -2, "low": -1}[row["level"]]
    if row.get("status") == "needs_review":
        return 0
    return {
        "decision": 1,
        "error": 2,
        "revert": 3,
        "inverse": 3,
        "manifest": 4,
        "package_context": 4,
        "dependent": 5,
        "related_test": 5,
        "test": 5,
        "ci": 5,
        "package": 5,
        "pair": 6,
        "rename": 4,
        "hotspot": 7,
        "package_edge": 5,
        "recent": 7,
        "missing": 4,
    }.get(row["kind"], 8)


def size(data):
    return len(json.dumps(data, ensure_ascii=False, indent=2).encode())


def fit(data, budget):
    rows = sorted(data["items"], key=priority)
    if budget is None:
        return dict(data, items=rows, omitted=0)
    if "inventory" in data:
        # Keep a sample of each category before long lists of tests or modules.
        seen = set()
        first, rest = [], []
        for row in rows:
            kind = row["kind"]
            (first if priority(row) < 3 or kind not in seen else rest).append(row)
            seen.add(kind)
        rows = first + rest
    for row in rows:
        if row["kind"] == "decision":
            # Manual link bookkeeping is for the editor. Keep each citation once.
            row.pop("manual_commits", None)
            row["commits"] = [oid for oid in row["commits"] if oid != row.get("git_commit")]
            for field in ("commits", "files", "error_ids"):
                if not row.get(field):
                    row.pop(field, None)
        if row.get("previous") == row.get("path"):
            row.pop("previous", None)
    report = dict(data, items=[], omitted=len(rows))
    costs = []
    for item in rows:
        text = json.dumps(item, ensure_ascii=False, indent=2)
        costs.append(len(text.encode()) + 4 * (text.count("\n") + 1) + 2)
    current = measurement.get()
    if current is not None:
        current.before_bytes = size(report) + sum(costs)
    if size(report) > budget:
        report["gaps"] = ["Limited coverage. Inspect the local scan."]
        report.pop("scope", None)
        report.pop("inventory", None)
    remaining = budget - size(report) - 2
    for item, cost in zip(rows, costs):
        if cost <= remaining:
            report["items"].append(item)
            report["omitted"] -= 1
            remaining -= cost
    return report
