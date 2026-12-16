"""Distinguish declared local references from inferred name matches."""
from collections import defaultdict

from .discovery import discover


def emit_graph(tree, facts, emit):
    packages = list(discover(tree, facts))
    index = defaultdict(list)
    for pkg in packages:
        if pkg.name:
            index[pkg.ecosystem, pkg.workspace, pkg.name].append(pkg)
        emit("package", pkg.path, pkg.name or pkg.root, package=pkg.root,
             ecosystem=pkg.ecosystem, workspace=pkg.workspace, manager=pkg.manager)
    for pkg in packages:
        for name, group, explicit in pkg.references:
            matches = index[pkg.ecosystem, pkg.workspace, name]
            if not matches and not explicit:
                continue
            if len(matches) != 1 or matches[0] == pkg:
                emit("unresolved", pkg.path, name, package=pkg.root, dependency=name, group=group,
                     reason="Non-unique or self reference" if matches else "No matching member in scope")
                continue
            target = matches[0]
            emit("package_edge", pkg.path, name, other=target.path, package=pkg.root,
                 target=target.root, dependency=name, group=group, ecosystem=pkg.ecosystem,
                 basis="observed" if explicit else "inferred")


def inventory(report, package=None):
    result = {k: report[k] for k in ("state", "head", "message", "gaps") if k in report}
    rows = report["items"]
    nodes = [x for x in rows if x["kind"] == "package" and package in (None, x["package"])]
    if package is not None and not nodes and result["state"] in ("current", "partial"):
        raise ValueError("Package missing from scan.")
    edges = [x for x in rows if x["kind"] == "package_edge"]
    result.update(packages=nodes,
                  dependencies=[e for e in edges if package in (None, e["package"])],
                  dependents=[e for e in edges if e["target"] == package],
                  unresolved=[x for x in rows if x["kind"] == "unresolved"
                              and package in (None, x["package"])])
    return result
