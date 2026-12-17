import json

import pytest
from test_git_discovery import commit, project as project
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.git_intelligence.service import report, scan
from agentmemory.git_intelligence.summary import summary
from agentmemory.git_intelligence.workspaces.graph import inventory


def put(root, path, text):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf8")


def test_mixed_workspace_and_cycles(project, monkeypatch):
    root = project.directory
    put(root, "package.json", '{"name":"web","workspaces":{"packages":["apps/*"]}}')
    put(root, "apps/client/package.json", '{"name":"client","devDependencies":{"@ui/lib":"workspace:*"}}')
    put(root, "apps/lib/package.json", '{"name":"@ui/lib","peerDependencies":{"client":"*"}}')
    put(root, "pyproject.toml", """[project]
name="server"
dependencies=["API_lib>=1"]
[tool.uv.workspace]
members=["libs/**"]
exclude=["libs/ignore"]
[tool.uv.sources]
api-lib={workspace=true}
""")
    put(root, "libs/api/pyproject.toml", '[project]\nname="api.lib"')
    put(root, "libs/ignore/pyproject.toml", '[project]\nname="api-lib"')
    for folder in ("libs/api", "libs/ignore"):
        put(root, folder+"/common.py", "pass")
        put(root, folder+"/test_common.py", "import common")
    commit(root, "Mixed")
    scan(project)
    result = inventory(report(project))
    assert len(result["packages"]) == 6
    assert len(result["dependencies"]) == 3
    assert inventory(report(project), ".")["dependencies"][0]["target"] == "libs/api"
    rows = report(project, package="libs/api", kind="import")["items"]
    assert len(rows) == 1 and rows[0]["other"] == "libs/api/common.py"
    assert summary(project, budget=4096)["workspace_count"] == 2
    monkeypatch.chdir(root)
    for args in (["packages"], ["dependencies","--package","apps/client"], ["findings","--package","apps/client"]):
        response = CliRunner().invoke(app, ["git", *args, "--json","--db",str(project.database)])
        assert response.exit_code == 0, response.output
        assert "apps/client" in response.stdout
    assert "apps/lib" in json.dumps(inventory(report(project), "apps/client")["dependents"])


def test_pnpm_quick_scan_and_unsafe_yaml(project):
    root = project.directory
    put(root, "pnpm-workspace.yaml", 'packages: ["apps/[ab]?", "!apps/ac"]')
    put(root, "package.json", '{"name":"root","optionalDependencies":{"lib":"workspace:*"}}')
    for name in ("ab","ac"):
        put(root, f"apps/{name}/package.json", '{"name":"lib"}')
    commit(root, "pnpm")
    scan(project, quick=True)
    assert inventory(report(project))["dependencies"][0]["target"] == "apps/ab"
    put(root, "pnpm-workspace.yaml", 'packages: ["apps/*"]')
    commit(root, "Ambiguous")
    scan(project)
    data = inventory(report(project))
    assert not data["dependencies"] and data["unresolved"]
    put(root, "pnpm-workspace.yaml", "packages: &a [*a]")
    commit(root, "Unsafe")
    assert scan(project)["state"] == "partial"
    assert not inventory(report(project))["dependencies"]


@pytest.mark.parametrize("count", [0, 1, 9, 10, 100])
def test_summary_baseline_is_exact_full_report(count, monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    rows = [
        {
            "kind": "import",
            "path": f"café_{index}.py",
            "other": "日本語 — ç",
            "sha256": "x" * 64,
            "head_sha256": "y" * 64,
            "id": index,
            "previous": f"old_{index}.py" if index % 3 == 0 else f"café_{index}.py",
            "rule": "r",
            "parents": [],
            "old": 1,
            "new": 2,
        }
        for index in range(count)
    ]
    monkeypatch.setattr(
        "agentmemory.git_intelligence.summary.report",
        lambda *args, **kwargs: {
            "head": "abc",
            "state": "ready",
            "message": "m",
            "commits": 1,
            "gaps": [],
            "config": {},
            "items": copy.deepcopy(rows),
        },
    )
    sample = BudgetMeasurement()
    token = measurement.set(sample)
    try:
        result = summary(object(), budget=10_000_000, kind="import")
    finally:
        measurement.reset(token)

    # Nothing is omitted at this budget, so the baseline must equal the
    # exact serialized report that is sent: stripped records, array
    # indentation and separators, and omitted=0 across digit boundaries.
    assert result["omitted"] == 0 and len(result["items"]) == count
    assert all("sha256" not in item for item in result["items"])
    sent = len(json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"))
    assert sample.before_bytes == sent


def test_summary_baseline_ignores_budget_and_lineage_truncation(monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    lineage = [
        {"path": f"renamed_{index}.py", "previous": f"old_{index}.py", "commit": "a" * 40}
        for index in range(18)
    ]
    rows = [
        {
            "kind": "import",
            "path": f"café_{index}.py",
            "other": "日本語 — ç",
            "sha256": "x" * 64,
            "previous": f"café_{index}.py",
        }
        for index in range(3)
    ]

    def fake_report(*args, **kwargs):
        return {
            "head": "abc",
            "state": "ready",
            "message": "m",
            "commits": 1,
            "gaps": [],
            "complete": True,
            "lineage": copy.deepcopy(lineage),
            "stop": "root",
            "config": {},
            "items": copy.deepcopy(rows),
        }

    monkeypatch.setattr("agentmemory.git_intelligence.summary.report", fake_report)
    baselines = []
    results = []
    for budget in (1024, 8192):
        sample = BudgetMeasurement()
        token = measurement.set(sample)
        try:
            result = summary(object(), budget=budget, file="renamed_17.py", kind="import")
        finally:
            measurement.reset(token)
        baselines.append(sample.before_bytes)
        results.append(result)

    # Varying only the budget must not move the baseline: it is measured
    # from the original complete lineage before truncation, even though
    # the small-budget response drops hops and flips complete/stop.
    assert baselines[0] == baselines[1]
    small, large = results
    assert small["complete"] is False and small["stop"] == "byte budget"
    assert len(small["lineage"]) < len(lineage)
    assert large["complete"] is True and large["lineage"] == lineage
    assert large["omitted"] == 0
    sent = len(json.dumps(large, ensure_ascii=False, indent=2).encode("utf-8"))
    assert baselines[1] == sent


def test_summary_exact_byte_budget_boundaries_and_digit_transitions(monkeypatch):
    import copy

    def make_rows(count, *, multibyte=False):
        return [
            {
                "kind": "import",
                "path": f"mod_çğışöü_{i:04d}.py" if multibyte else f"mod_{i:04d}.py",
                "other": "日本語 🚀" if multibyte else "target.py",
                "sha256": "x" * 64,
                "previous": f"mod_çğışöü_{i:04d}.py" if multibyte else f"mod_{i:04d}.py",
            }
            for i in range(count)
        ]

    def run_with(rows, budget):
        monkeypatch.setattr(
            "agentmemory.git_intelligence.summary.report",
            lambda *args, **kwargs: {
                "head": "abc",
                "state": "ready",
                "message": "m",
                "commits": 1,
                "gaps": [],
                "config": {},
                "items": copy.deepcopy(rows),
            },
        )
        return summary(object(), budget=budget, kind="import")

    # Exact full-fit, -1 byte, and +1 byte across 9/10, 99/100, and multibyte Unicode payloads.
    for count, multibyte in ((10, False), (10, True), (100, False)):
        rows = make_rows(count, multibyte=multibyte)
        full = run_with(rows, budget=10_000_000)
        assert full["omitted"] == 0 and len(full["items"]) == count
        exact_bytes = len(json.dumps(full, ensure_ascii=False, indent=2).encode("utf-8"))

        exact = run_with(rows, budget=exact_bytes)
        assert exact["omitted"] == 0 and len(exact["items"]) == count
        assert len(json.dumps(exact, ensure_ascii=False, indent=2).encode("utf-8")) == exact_bytes

        one_over = run_with(rows, budget=exact_bytes + 1)
        assert one_over["omitted"] == 0 and len(one_over["items"]) == count

        one_under = run_with(rows, budget=exact_bytes - 1)
        assert one_under["omitted"] == 1 and len(one_under["items"]) == count - 1
        assert len(json.dumps(one_under, ensure_ascii=False, indent=2).encode("utf-8")) <= exact_bytes - 1

    # Small trailing item still fits even when an earlier large item is skipped and remaining < 150 bytes.
    mixed = [
        {"kind": "manifest", "path": "pyproject.toml", "title": "A" * 400, "previous": "pyproject.toml"},
        {"kind": "fix", "path": "a.py", "previous": "a.py"},
    ]
    just_small = run_with([mixed[1]], budget=10_000_000)
    tight_budget = len(json.dumps(just_small, ensure_ascii=False, indent=2).encode("utf-8"))
    packed_mixed = run_with(mixed, budget=tight_budget)
    assert [item["path"] for item in packed_mixed["items"]] == ["a.py"]
    assert packed_mixed["omitted"] == 1
    assert len(json.dumps(packed_mixed, ensure_ascii=False, indent=2).encode("utf-8")) <= tight_budget

    # 1,000-row and 10,000-row determinism & O(N) packing across 999->1000 omitted boundary.
    for count in (1000, 10000):
        rows = make_rows(count, multibyte=True)
        first = run_with(rows, budget=4096)
        second = run_with(rows, budget=4096)
        assert first == second
        encoded = json.dumps(first, ensure_ascii=False, indent=2).encode("utf-8")
        assert len(encoded) <= 4096
        assert first["omitted"] == count - len(first["items"])
        assert len(first["items"]) > 0
