"""Explain file-level review priority using only the saved scan and scoped links."""

from collections import defaultdict

from .history import history


def unavailable(path, reason):
    return dict(kind="risk", path=path, basis="inferred", level="unknown", reason=reason)


def _changes(rows, path, chain):
    # History is newest first. Follow only exact moves recorded for this file.
    if chain["stop"] == "outside current tree":
        return {}
    moves = {hop["commit"]: hop["previous_path"] for hop in chain["lineage"]}
    changes = {}
    for row in rows:
        if row.get("path") != path or "action" not in row or row.get("binary"):
            continue
        oid = row["commit"]
        changes[oid] = row
        if oid == chain.get("created") or row["action"] == "A":
            break
        if row["action"] == "R100":
            if oid not in moves:
                break
            path = moves[oid]
    return changes


def _coverage(report, chain, changes):
    if report["state"] != "current":
        return "Scan coverage is incomplete."
    if report["scope"]["quick"] or report["scope"]["narrowed"]:
        return "Run a full, unfiltered scan."
    if not chain["complete"]:
        return "History incomplete (" + chain["stop"] + ")."
    if chain.get("created") not in changes:
        return "Creation evidence unavailable."
    if len(changes) < 2:
        return "Fewer than two observed commits."
    return ""


def assess(report, rows, chains, aliases, decisions, errors):
    """Count each commit once and keep error links specific to each selected file."""
    inverses = defaultdict(set)
    for row in rows:
        if row["kind"] == "inverse":
            inverses[row["path"]].add(row["commit"])

    observed = set()
    for path, chain in chains.items():
        changes = _changes(rows, path, chain)
        observed.update((row["path"], oid) for oid, row in changes.items())
        fixes = [oid for oid, row in changes.items() if row["kind"] == "fix"]
        reversals = [
            oid for oid, row in changes.items()
            if row["kind"] == "revert" or oid in inverses[row["path"]]
        ]
        links = {
            row["decision_id"]: row for row in decisions
            if aliases[path].intersection(row["files"])
        }
        stale = sorted(key for key, row in links.items() if row["status"] == "needs_review")
        failures = sorted({
            row["error_id"] for row in errors
            if aliases[path].intersection(row["files"]) or links.keys() & set(row["decisions"])
        })
        signals = []
        if stale:
            signals.append("Recheck decision #" + str(stale[0]))
        if failures:
            signals.append("Linked error #" + str(failures[0]))
        if reversals:
            signals.append("Possible reversal " + reversals[0][:10])
        if len(fixes) >= 2:
            signals.append("Repeated fixes including " + fixes[0][:10])
        if len(changes) >= 10:
            signals.append("Frequent changes")

        gap = _coverage(report, chain, changes)
        if gap:
            level = "unknown"
        elif stale or len(signals) >= 2:
            level = "high"
        elif signals:
            level = "medium"
        else:
            level = "low"

        yield dict(
            kind="risk", path=path, basis="inferred", level=level,
            changes=len(changes), fixes=len(fixes), reversals=len(reversals),
            decisions=len(links), errors=len(failures),
            reason=". ".join(filter(None, [gap.rstrip("."), *signals])) or "No elevated signals in scope",
        )

    # Include citations across exact renames, excluding earlier uses of the same name.
    relevant = [row for row in rows if (row.get("path"), row.get("commit")) in observed]
    yield from history(relevant, {path for path, _ in observed})
