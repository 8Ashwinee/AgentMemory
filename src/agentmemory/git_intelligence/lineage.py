"""Build bounded exact path chains at scan time. Never follow an old name past creation."""
import json


def build(tree, records, shallow):
    active = {path: path for path in tree}
    out = {path: dict(lineage=[], complete=False, stop="scan window") for path in tree}
    for oid, entry in records.items():
        if not active:
            break
        if len(entry["parents"]) > 1 or entry["total"] != len(entry["changes"]):
            for current in active.values():
                out[current]["stop"] = "merge or truncated change"
            break
        moves = {}
        for change in entry["changes"]:
            path, old = change["path"], change["previous"]
            if path not in active:
                continue
            current = active[path]
            line = out[current]
            action = change["action"]
            if action == "M":
                continue
            active.pop(path)
            if action == "A" and not (shallow and not entry["parents"]):
                line.update(complete=True, stop="creation", created=oid)
            elif action == "R100" and change["old"] == change["new"] and len(line["lineage"]) < 100:
                line["lineage"].append(dict(previous_path=old, path=path, commit=oid))
                moves[old] = current
            else:
                line["stop"] = "missing or ambiguous history"
        for old, current in moves.items():
            if old in active:
                out[current]["stop"] = "ambiguous path"
            else:
                active[old] = current
        if entry.get("excluded"):
            for current in active.values():
                out[current]["stop"] = "excluded change"
            break
    return out


def lookup(db, project, slot, path):
    row = db.execute("SELECT item FROM git_lineage WHERE project=? AND checkout=? AND path=?",
                     (project, slot, path)).fetchone()
    return json.loads(row[0]) if row else dict(lineage=[], complete=False, stop="outside current tree")
