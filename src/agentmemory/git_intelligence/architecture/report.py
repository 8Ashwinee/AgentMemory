"""Assemble deterministic architecture reports with package-first zoom and UTF-8 byte budgets."""

from collections import Counter
import json

from ..._mcp.context_budget import measurement
from .layers import LAYER_ORDER, layer_items

PACKAGE_SUMMARY_MODULE_LIMIT = 40
PACKAGE_SUMMARY_EDGE_LIMIT = 60

KIND_PRIORITY = {
    "cycle": 0,
    "unresolved": 1,
    "entry_point": 2,
    "layer": 3,
    "package": 4,
    "package_edge": 5,
    "module_edge": 6,
    "module": 7,
}


def _json_size(obj: dict) -> int:
    return len(json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8"))


def _item_sort_key(item: dict) -> tuple:
    kind = item["kind"]
    return (
        KIND_PRIORITY.get(kind, 8),
        0 if item.get("scope") == "package" else 1,
        0 if item.get("basis") == "observed" else 1,
        item.get("package", ""),
        item.get("path", ""),
        item.get("source", ""),
        item.get("target", ""),
        item.get("layer", ""),
        tuple(item.get("nodes", ())),
    )


def _package_rollups(graph: dict) -> dict[str, dict[str, int]]:
    rollups = {
        pkg: {
            "modules": 0,
            "module_edges": 0,
            "module_cycles": 0,
            "isolated_modules": 0,
            "unresolved_imports": 0,
        }
        for pkg in graph["packages"]
    }
    for mod in graph["modules"].values():
        slot = rollups[mod["package"]]
        slot["modules"] += 1
        if mod["isolated"]:
            slot["isolated_modules"] += 1
    for edge in graph["module_edges"]:
        rollups[edge["package"]]["module_edges"] += 1
    for cycle in graph["cycles"]:
        if cycle["scope"] == "module" and cycle["package"] in rollups:
            rollups[cycle["package"]]["module_cycles"] += 1
    for item in graph["unresolved"]:
        if item["scope"] == "module" and item["package"] in rollups:
            rollups[item["package"]]["unresolved_imports"] += 1
    return rollups


def _package_item(pkg: dict, rollup: dict[str, int]) -> dict:
    item = {
        "kind": "package",
        "package": pkg["package"],
        "path": pkg["path"],
        "name": pkg["name"],
        "ecosystem": pkg["ecosystem"],
        "manager": pkg["manager"],
        "workspace": pkg["workspace"],
        "layer": pkg["layer"],
        "layer_basis": pkg["layer_basis"],
        "layer_reason": pkg["layer_reason"],
        "in_degree": pkg["in_degree"],
        "out_degree": pkg["out_degree"],
        "in_cycle": pkg["in_cycle"],
        "basis": pkg["basis"],
        "commit": pkg["commit"],
        **rollup,
    }
    if len(pkg["manifests"]) > 1:
        item["manifests"] = pkg["manifests"]
    return item


def _module_item(mod: dict) -> dict:
    item = {
        "kind": "module",
        "package": mod["package"],
        "path": mod["path"],
        "language": mod["language"],
        "layer": mod["layer"],
        "layer_basis": mod["layer_basis"],
        "layer_reason": mod["layer_reason"],
        "isolated": mod["isolated"],
        "in_cycle": mod["in_cycle"],
        "in_degree": mod["in_degree"],
        "out_degree": mod["out_degree"],
        "basis": mod["basis"],
        "commit": mod["commit"],
    }
    if mod["limitation"]:
        item["limitation"] = mod["limitation"]
    return item


def build_report(
    base: dict,
    graph: dict,
    layers: dict,
    *,
    package: str = "",
    head: str = "",
    module_limit: int = PACKAGE_SUMMARY_MODULE_LIMIT,
    edge_limit: int = PACKAGE_SUMMARY_EDGE_LIMIT,
) -> dict:
    """Build an unbudgeted deterministic architecture report with package-first zoom."""
    rollups = _package_rollups(graph)
    all_packages = sorted(graph["packages"])

    if package:
        level = "module"
        selected_packages = [package]
        pkg_edges = [e for e in graph["package_edges"] if e["source"] == package or e["target"] == package]
        modules = [m for m in graph["modules"].values() if m["package"] == package]
        mod_edges = [e for e in graph["module_edges"] if e["package"] == package]
        cycles = [
            c
            for c in graph["cycles"]
            if (c["scope"] == "module" and c["package"] == package)
            or (c["scope"] == "package" and package in c["nodes"])
        ]
        entries = [e for e in graph["entry_points"] if e["package"] == package]
        unresolved = [u for u in graph["unresolved"] if u["package"] == package]
        mod_commits = {m["path"]: m["commit"] for m in modules}
        layer_summary_items = layer_items(
            layers["module_by_package"].get(package, {}),
            scope="module",
            package=package,
            commits=mod_commits,
            head=head,
        )
        layer_counts = Counter(m["layer"] for m in modules)
    else:
        large_multi = len(all_packages) > 1 and (
            len(graph["modules"]) > module_limit or len(graph["module_edges"]) > edge_limit
        )
        level = "package" if large_multi else "module"
        selected_packages = all_packages
        pkg_edges = list(graph["package_edges"])
        modules = list(graph["modules"].values())
        mod_edges = list(graph["module_edges"])
        if level == "package":
            cycles = [c for c in graph["cycles"] if c["scope"] == "package"]
            entries = [e for e in graph["entry_points"] if e["scope"] == "package" or e["via"] == "manifest"]
            unresolved = [u for u in graph["unresolved"] if u["scope"] == "package"]
            pkg_commits = {k: v["commit"] for k, v in graph["packages"].items()}
            layer_summary_items = layer_items(
                layers["package"], scope="package", package="", commits=pkg_commits, head=head
            )
            layer_counts = Counter(graph["packages"][k]["layer"] for k in selected_packages)
        else:
            cycles = list(graph["cycles"])
            entries = list(graph["entry_points"])
            unresolved = list(graph["unresolved"])
            mod_commits = {m["path"]: m["commit"] for m in modules}
            layer_summary_items = layer_items(
                layers["module_all"], scope="module", package="", commits=mod_commits, head=head
            )
            if len(all_packages) > 1:
                pkg_commits = {k: v["commit"] for k, v in graph["packages"].items()}
                layer_summary_items.extend(
                    layer_items(
                        layers["package"], scope="package", package="", commits=pkg_commits, head=head
                    )
                )
            layer_counts = Counter(m["layer"] for m in modules)

    items: list[dict] = []
    items.extend(cycles)
    items.extend(unresolved)
    items.extend(entries)
    items.extend(layer_summary_items)
    items.extend(_package_item(graph["packages"][k], rollups[k]) for k in selected_packages)
    items.extend(pkg_edges)
    if level == "module":
        items.extend(mod_edges)
        items.extend(_module_item(m) for m in sorted(modules, key=lambda m: m["path"]))

    items.sort(key=_item_sort_key)

    notes = list(graph["notes"])
    if level == "package":
        notes.insert(
            0,
            "Large multi-package graph summarized at package level. Filter with package to inspect modules.",
        )

    result = dict(base)
    result["scope"] = {
        **base.get("scope", {}),
        "package": package or None,
        "level": level,
        "languages": sorted({m["language"] for m in modules}) if package else graph["languages"],
    }
    result["packages"] = all_packages
    result["summary"] = {
        "level": level,
        "packages": len(selected_packages),
        "modules": len(modules),
        "package_edges": len(pkg_edges),
        "module_edges": len(mod_edges),
        "cycles": len(cycles),
        "total_cycles": len(graph["cycles"]) if not package else len(cycles),
        "entry_points": len(entries),
        "isolated_modules": sum(1 for m in modules if m["isolated"]),
        "unresolved": len(unresolved),
        "unclassified": layer_counts.get("unclassified", 0),
        "layers": {layer: layer_counts.get(layer, 0) for layer in LAYER_ORDER},
    }
    if notes:
        result["notes"] = notes
    result["items"] = items
    return result


def pack(data: dict, budget: int | None) -> dict:
    """Fit intact architecture items into a UTF-8 byte budget and report omissions."""
    rows = list(data.get("items", []))
    if budget is None:
        return dict(data, items=rows, omitted=0)

    report = dict(data, items=[], omitted=len(rows))
    current = measurement.get()
    if current is not None:
        current.before_bytes = _json_size(dict(data, omitted=0))

    first_cost = 0
    if rows:
        first_encoded = json.dumps(rows[0], ensure_ascii=False, indent=2)
        first_cost = len(first_encoded.encode("utf-8")) + 4 * (first_encoded.count("\n") + 1) + 2
    min_headroom = min(max(0, budget - 320), max(420, first_cost + 16)) if rows else 0
    if _json_size(report) > budget - min_headroom:
        report.pop("notes", None)
        report.pop("packages", None)
    if _json_size(report) > budget - min_headroom:
        report.pop("scope", None)
    if _json_size(report) > budget - min_headroom:
        report.pop("summary", None)
    if _json_size(report) > budget:
        report["gaps"] = ["Limited coverage. Inspect the local scan."]

    used = _json_size(report)
    for item in rows:
        encoded = json.dumps(item, ensure_ascii=False, indent=2)
        est = len(encoded.encode("utf-8")) + 4 * (encoded.count("\n") + 1) + 2
        if used + est > budget + 32:
            continue
        candidate = dict(report, items=[*report["items"], item], omitted=report["omitted"] - 1)
        new_size = _json_size(candidate)
        if new_size <= budget:
            report["items"].append(item)
            report["omitted"] -= 1
            used = new_size

    return report
