"""Resolve members inside the nearest workspace of the same ecosystem."""
from pathlib import PurePosixPath as Path

from .models import Package
from .patterns import included


def discover(tree, facts):
    roots, candidates = {}, []
    for path, blob in tree.items():
        meta = facts[path, blob].get("_workspace")
        if not meta:
            continue
        parent = Path(path).parent
        ecosystem = "python" if meta["manager"] == "uv" else "javascript"
        key = ecosystem, parent
        if meta["rules"] is not None and (key not in roots or meta["manager"] == "pnpm"):
            roots[key] = meta
        if meta["manager"] != "pnpm":
            candidates.append((path, parent, ecosystem, meta))
    for path, parent, ecosystem, meta in candidates:
        owner, manager = parent, "standalone"
        for root in (parent, *parent.parents):
            config = roots.get((ecosystem, root))
            if config:
                if root == parent or included(parent.relative_to(root).as_posix(), config["rules"]):
                    owner, manager = root, config["manager"]
                break
        yield Package(str(parent), path, meta["name"], ecosystem, str(owner), manager, tuple(meta["refs"]))


def nearest(path, roots):
    return next((str(p) for p in Path(path).parents if str(p) in roots), ".")
