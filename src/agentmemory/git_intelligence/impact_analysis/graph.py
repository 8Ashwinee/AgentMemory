from collections import Counter, defaultdict
from pathlib import PurePosixPath


def hotspots(rows):
    fixes = Counter(r["path"] for r in rows if r["kind"] == "fix")
    added, removed = Counter(), Counter()
    for row in rows:
        if "date" in row:
            added[row["path"]] += row.get("added", 0)
            removed[row["path"]] += row.get("removed", 0)
    result = [
        {
            "kind": "hotspot",
            "path": r["path"],
            "commits": r["commits"],
            "lines": r["lines"],
            "fixes": fixes[r["path"]],
            "added": added[r["path"]],
            "removed": removed[r["path"]],
            "last": r["last"],
            "commit": r["commit"],
            "basis": "observed",
        }
        for r in rows
        if r["kind"] == "activity"
    ]
    return sorted(result, key=lambda r: (-r["commits"], -r["fixes"], r["path"]))


def pairs(rows, paths):
    return sorted(
        (
            {
                "kind": "pair",
                "path": r["path"],
                "other": r["other"],
                "shared": r["shared"],
                "union": r["union"],
                "jaccard": r["jaccard"],
                "basis": "inferred",
                "commit": r["commit"],
            }
            for r in rows
            if r["kind"] == "pair" and paths.intersection((r["path"], r["other"]))
        ),
        key=lambda r: -r["jaccard"],
    )


def package_for(path, nodes):
    return next((p for p in nodes if p == "." or path == p or path.startswith(p + "/")), None)


def impact(rows, paths, depth):
    result = []
    tests = {r["path"] for r in rows if r["kind"] == "test"}
    nodes = sorted({r["package"] for r in rows if r["kind"] == "package"}, key=len, reverse=True)
    packages = {p for path in paths if (p := package_for(path, nodes))}
    for p in sorted(packages):
        result.append({"kind": "package_context", "path": p, "basis": "inferred"})
    for kind, roots, source, target in (
        ("import", paths, "path", "other"),
        ("package_edge", packages, "package", "target"),
    ):
        reverse = defaultdict(list)
        for r in rows:
            if r["kind"] == kind:
                reverse[r[target]].append(r)
        visited = set(roots)
        frontier = roots
        for level in range(1, depth + 1):
            following = set()
            for node in sorted(frontier):
                for r in reverse[node]:
                    name = r[source]
                    if name in visited:
                        continue
                    following.add(name)
                    result.append(
                        {
                            "kind": "dependent",
                            "via": kind,
                            "path": name,
                            "target": node,
                            "depth": level,
                            "basis": r["basis"],
                            "commit": r["commit"],
                        }
                    )
            visited.update(following)
            frontier = following
    shared = pairs(rows, paths)
    candidates = {r["path"]: "import" for r in result if r["kind"] == "dependent" and r["path"] in tests}
    for pair in shared:
        for path in (pair["path"], pair["other"]):
            if path in tests and path not in paths:
                candidates.setdefault(path, "co-change")
    stems = {PurePosixPath(p).stem for p in paths}
    for test in sorted(tests - paths):
        if PurePosixPath(test).stem.removeprefix("test_").removesuffix("_test") in stems:
            candidates.setdefault(test, "filename")
    result.extend(
        {"kind": "related_test", "path": k, "via": v, "basis": "inferred"} for k, v in candidates.items()
    )
    return result + shared
