"""Match exact inverse file transitions within a linear history segment."""


def candidates(records):
    previous = {}
    parent = None
    for oid, entry in reversed(records.items()):
        if entry["parents"] != [parent]:
            previous.clear()
        parent = oid
        files = entry["changes"]
        if (
            len(entry["parents"]) > 1
            or entry.get("excluded")
            or len(files) != entry["total"]
            or not files
            or any(f.get("binary") or f["old"] == f["new"] for f in files)
        ):
            continue
        key = frozenset(
            (f["previous"], f["path"], f["old"], f["new"], f.get("modes", "")) for f in files
        )
        inverse = frozenset(
            (b, a, y, x, ":".join(reversed(mode.split(":")))) for a, b, x, y, mode in key
        )
        if (
            inverse in previous
            and not entry["target"]
            and not entry["subject"].lower().startswith("revert")
        ):
            for f in files:
                yield oid, f["path"], previous[inverse]
        previous[key] = oid
