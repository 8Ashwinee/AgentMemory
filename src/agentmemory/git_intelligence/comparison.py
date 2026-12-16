"""Compare structural facts separately from a moving history window."""
import json
from collections import Counter

from .._mcp.database import _read_database
from ..database.store import find_git_project_id
from . import cache
from .reader import ScanError
from .scan import context


def _index(db, args, previous, kind):
    table = "git_previous_finding" if previous else "git_finding"
    entries = {}
    for (raw,) in db.execute(f"SELECT item FROM {table} WHERE project=? AND checkout=?", args):
        item = json.loads(raw)
        if kind and item["kind"] != kind:
            continue
        if item["freshness"] == "historical":
            key = ("history", item["id"])
        elif "language" in item:
            key = ("file", item["path"])
        else:
            key = ("relation", item["kind"], item["path"], item.get("other",""),
                   item.get("group",""), item.get("module",""), item.get("dependency",""), item["title"])
        entries[key] = item
    return entries


def compare(memory, kind=""):
    checkout, slot, _ = context(memory)
    if not checkout:
        raise ScanError("No commit to compare.")
    empty = dict(state="no_baseline", items=[], message="Run two distinct scans with matching scope.")
    with _read_database(memory.database) as db:
        if not cache.exists(db, "git_previous_scan"):
            return empty
        project = find_git_project_id(db, memory.scope)
        args = (project, slot)
        current = cache.previous(db, *args)
        if not current:
            return empty
        if current["head"] != checkout.commit:
            raise ScanError("Refresh the scan before comparing.")
        row = db.execute("SELECT info FROM git_previous_scan WHERE project=? AND checkout=?", args).fetchone()
        if not row:
            return empty
        prior = json.loads(row[0])
        old, new = (_index(db, args, flag, kind) for flag in (True, False))
        partial = bool(prior["gaps"] or current["gaps"])
        items, counts, paths = [], Counter(), set()
        for key in sorted(old.keys() | new.keys()):
            a, b = old.get(key), new.get(key)
            item = b or a
            if a and b:
                if key[0] == "history" or _facts(a) == _facts(b):
                    continue
                change = "changed"
            elif key[0] == "history":
                change = "entered_window" if b else "left_window"
            elif partial:
                change = "newly_observed" if b else "unconfirmed"
            else:
                change = "added" if b else "removed"
            if key[0] == "file":
                paths.add(item["path"])
            counts[change] += 1
            items.append(dict(change=change, kind=item["kind"], path=item["path"],
                              title=item["title"], commit=item["commit"], other=item.get("other")))
        from .impact import affected
        ids = affected(db, project, paths)
    if context(memory)[0] != checkout:
        raise ScanError("Checkout changed. Retry.")
    return dict(state="partial" if partial else "available", previous=prior["head"], current=current["head"],
                counts=dict(counts), items=items, affected_decision_ids=ids,
                gaps=sorted(set(prior["gaps"] + current["gaps"])))


def _facts(item):
    return {k: v for k, v in item.items() if k not in {"id", "commit", "rule"}}
