from .impact_analysis.graph import hotspots


def overview(rows):
    for r in rows:
        if r["kind"] in (
            "manifest",
            "module",
            "test",
            "ci",
            "package",
            "package_edge",
            "revert",
            "inverse",
            "dependency",
        ):
            yield {
                k: r[k]
                for k in (
                    "kind",
                    "title",
                    "path",
                    "commit",
                    "basis",
                    "target",
                    "other",
                    "language",
                    "reason",
                    "date",
                    "dependencies",
                    "manager",
                )
                if k in r
            }
    yield from hotspots(rows)[:10]
    for r in rows:
        if "date" in r and r["kind"] not in ("merge", "revert", "inverse", "dependency"):
            yield {
                "kind": "recent",
                "path": r["path"],
                "commit": r["commit"],
                "subject": r.get("subject"),
                "basis": "observed",
            }
