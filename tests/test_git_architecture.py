import asyncio
from dataclasses import replace
import json
import sys

from mcp import Client, StdioServerParameters
import pytest
from test_git_discovery import commit, git
from test_git_discovery import project as project
from typer.testing import CliRunner

from agentmemory._mcp.launch import server_args
from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.architecture.service import analyze
from agentmemory.git_intelligence.reader import ScanError
from agentmemory.git_intelligence.service import scan
from agentmemory.project import resolve_git_project


def put(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def by_kind(report, kind):
    return [row for row in report["items"] if row["kind"] == kind]


def test_single_package_layers_entry_points_isolated_and_cli(project, monkeypatch):
    root = project.directory
    put(
        root,
        "pyproject.toml",
        '[project]\nname="demo"\ndependencies=["redis"]\n[project.scripts]\ndemo="cli:main"\n',
    )
    put(root, "cli.py", "import service\nimport json\nimport redis\n")
    put(root, "service.py", "import store\n")
    put(root, "store.py", "VALUE = 1\n")
    # Directory name intentionally resembles an architecture layer to verify names are never trusted.
    put(root, "services/orphan.py", "x = 42\n")
    put(root, "tests/test_service.py", "import service\n")
    oid = commit(root, "feat: add layered demo")
    scan(project)

    report = analyze(project)
    assert report["state"] == "current"
    assert report["summary"]["level"] == "module"
    assert report["summary"]["packages"] == 1
    assert report["summary"]["modules"] == 4
    assert report["summary"]["isolated_modules"] == 1
    assert report["summary"]["cycles"] == 0

    modules = {m["path"]: m for m in by_kind(report, "module")}
    assert set(modules) == {"cli.py", "service.py", "store.py", "services/orphan.py"}
    assert modules["cli.py"]["layer"] == "entry"
    assert modules["service.py"]["layer"] == "intermediate"
    assert modules["store.py"]["layer"] == "foundation"
    assert modules["services/orphan.py"]["isolated"] is True
    assert modules["services/orphan.py"]["layer"] == "unclassified"
    assert all(m["layer_basis"] == "inferred" and m["commit"] == oid for m in modules.values())

    edges = {(e["source"], e["target"]) for e in by_kind(report, "module_edge")}
    assert edges == {("cli.py", "service.py"), ("service.py", "store.py")}

    entries = by_kind(report, "entry_point")
    assert any(
        e["path"] == "cli.py" and e["via"] == "manifest" and e["basis"] == "observed" and e["target"] == "cli:main"
        for e in entries
    )
    assert not by_kind(report, "unresolved")

    monkeypatch.chdir(root)
    cli = CliRunner().invoke(app, ["git", "architecture", "--db", str(project.database), "--json"])
    assert cli.exit_code == 0, cli.output
    assert json.loads(cli.stdout) == report


def test_multi_package_js_ts_and_python_with_package_drilldown(project, monkeypatch):
    root = project.directory
    put(root, "package.json", '{"name":"web-root","workspaces":["apps/*","libs/*"]}')
    put(
        root,
        "apps/web/package.json",
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}',
    )
    put(root, "apps/web/src/index.ts", "export const app = 1;\n")
    put(root, "libs/ui/package.json", '{"name":"@org/ui","main":"src/button.js"}')
    put(root, "libs/ui/src/button.js", "export const button = 2;\n")
    put(
        root,
        "pyproject.toml",
        '[project]\nname="py-root"\ndependencies=["core-lib"]\n'
        '[tool.uv.workspace]\nmembers=["py/*"]\n'
        '[tool.uv.sources]\ncore-lib={workspace=true}\n',
    )
    put(root, "py/core/pyproject.toml", '[project]\nname="core-lib"\n')
    put(root, "py/core/runner.py", "import helper\n")
    put(root, "py/core/helper.py", "OK = True\n")
    commit(root, "feat: add mixed workspace")
    scan(project)

    full = analyze(project)
    assert full["summary"]["packages"] == 4
    pkg_edges = {(e["source"], e["target"]): e for e in by_kind(full, "package_edge")}
    assert ("apps/web", "libs/ui") in pkg_edges
    assert pkg_edges[("apps/web", "libs/ui")]["basis"] == "observed"
    assert (".", "py/core") in pkg_edges
    assert any("JavaScript/TypeScript" in note for note in full.get("notes", []))

    # Large-graph progressive zoom starts at package level and drills into a package.
    zoomed = analyze(project, module_limit=2)
    assert zoomed["summary"]["level"] == "package"
    assert not by_kind(zoomed, "module")
    assert not by_kind(zoomed, "module_edge")
    assert by_kind(zoomed, "package") and by_kind(zoomed, "package_edge")

    drilled = analyze(project, package="py/core", module_limit=2)
    assert drilled["summary"]["level"] == "module"
    assert drilled["scope"]["package"] == "py/core"
    assert {m["path"] for m in by_kind(drilled, "module")} == {"py/core/runner.py", "py/core/helper.py"}
    assert {(e["source"], e["target"]) for e in by_kind(drilled, "module_edge")} == {
        ("py/core/runner.py", "py/core/helper.py")
    }

    monkeypatch.chdir(root)
    cli = CliRunner().invoke(
        app, ["git", "architecture", "--package", "apps/web", "--db", str(project.database), "--json"]
    )
    assert cli.exit_code == 0, cli.output
    web = json.loads(cli.stdout)
    assert web["scope"]["package"] == "apps/web"
    assert any(e["path"] == "apps/web/src/index.ts" and e["via"] == "manifest" for e in by_kind(web, "entry_point"))
    assert by_kind(web, "module")[0]["layer"] == "unclassified"


def test_cycles_same_named_modules_and_missing_imports(project):
    root = project.directory
    put(root, "package.json", '{"name":"ws","workspaces":["pkg/*"]}')
    put(root, "pkg/a/package.json", '{"name":"pkg-a","dependencies":{"pkg-b":"workspace:*"}}')
    put(root, "pkg/b/package.json", '{"name":"pkg-b","dependencies":{"pkg-a":"workspace:*"}}')
    put(root, "a.py", "import b\nimport missing_lib\n")
    put(root, "b.py", "import a\n")
    put(root, "alpha/utils.py", "X = 1\n")
    put(root, "beta/utils.py", "Y = 2\n")
    put(root, "ambiguous.py", "import utils\n")
    put(root, "qualified.py", "import alpha.utils\n")
    commit(root, "feat: add cycle, duplicate stems and missing import")
    scan(project)

    report = analyze(project)
    cycles = by_kind(report, "cycle")
    pkg_cycle = next(c for c in cycles if c["scope"] == "package")
    mod_cycle = next(c for c in cycles if c["scope"] == "module")
    assert pkg_cycle["nodes"] == ["pkg/a", "pkg/b", "pkg/a"]
    assert pkg_cycle["basis"] == "observed"
    assert mod_cycle["nodes"] == ["a.py", "b.py", "a.py"]
    assert mod_cycle["basis"] == "inferred"
    assert len(mod_cycle["edges"]) == 2

    modules = {m["path"]: m for m in by_kind(report, "module")}
    assert modules["a.py"]["in_cycle"] is True and modules["a.py"]["layer"] == "unclassified"
    assert modules["b.py"]["in_cycle"] is True and modules["b.py"]["layer"] == "unclassified"

    mod_edges = {(e["source"], e["target"]): e for e in by_kind(report, "module_edge")}
    assert ("qualified.py", "alpha/utils.py") in mod_edges
    assert mod_edges[("qualified.py", "alpha/utils.py")]["via"] == "qualified_import"
    assert not any(src == "ambiguous.py" for src, _ in mod_edges)

    unresolved = by_kind(report, "unresolved")
    ambiguous = next(u for u in unresolved if u["path"] == "ambiguous.py" and u["target"] == "utils")
    assert ambiguous["candidates"] == ["alpha/utils.py", "beta/utils.py"]
    missing = next(u for u in unresolved if u["path"] == "a.py" and u["target"] == "missing_lib")
    assert missing["scope"] == "module" and missing["basis"] == "inferred"


def test_stale_missing_invalid_deterministic_and_readonly(project):
    root = project.directory
    # Empty repo before any commit — must not create SQLite database.
    empty = analyze(project)
    assert empty["state"] == "empty" and not empty["items"]
    assert not project.database.exists()

    put(root, "app.py", "import helper\n")
    put(root, "helper.py", "X = 1\n")
    commit(root, "feat: initial")

    # Unscanned repo — must not create SQLite database or run a scan.
    unscanned = analyze(project)
    assert unscanned["state"] == "unscanned" and not unscanned["items"]
    assert not project.database.exists()

    scan(project)

    def snapshot():
        return (
            project.database.read_bytes(),
            git(root, "rev-parse", "HEAD"),
            git(root, "ls-files", "--stage"),
            (root / ".git/config").read_bytes(),
        )

    before = snapshot()
    first = analyze(project)
    second = analyze(project)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert snapshot() == before

    with pytest.raises(ScanError):
        analyze(project, package="../escape")
    with pytest.raises(ScanError):
        analyze(project, package="missing-pkg")
    with pytest.raises(ScanError):
        analyze(project, budget=512)

    put(root, "helper.py", "X = 2\n")
    commit(root, "fix: bump helper")
    stale = analyze(project)
    assert stale["state"] == "stale" and not stale["items"]
    assert snapshot()[0] == before[0]


def test_independent_clone_and_mcp_small_budget(project, tmp_path):
    root = project.directory
    put(root, "a.py", "import b\nimport missing_dep\n")
    put(root, "b.py", "import a\n")
    for idx in range(8):
        put(root, f"mod_{idx}.py", f"VAL = {idx}\n")
    commit(root, "feat: architecture fixture")
    scan(project)

    clone = tmp_path / "independent-clone"
    git(tmp_path, "clone", "-q", str(root), str(clone))
    cloned_memory = Dashboard(clone, resolve_git_project(clone), project.database)
    assert analyze(cloned_memory)["state"] == "unscanned"
    assert analyze(project)["state"] == "current"

    db_before = project.database.read_bytes()

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=server_args(root, project.database),
            cwd=tmp_path,
            env={"AGENTMEMORY_USAGE": "0"},
        )
        async with Client(params, read_timeout_seconds=20) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert "git_architecture" in tools
            assert tools["git_architecture"].annotations.read_only_hint is True

            small = await client.call_tool("git_architecture", {"byte_budget": 1024})
            assert not small.is_error
            text = small.content[0].text
            assert len(text.encode("utf-8")) <= 1024
            payload = small.structured_content
            assert payload["items"] and payload["omitted"] > 0
            # Cycles and unresolved links take priority over lower-priority items.
            assert payload["items"][0]["kind"] == "cycle"

            full = await client.call_tool("git_architecture", {"byte_budget": 8192})
            assert not full.is_error
            assert len(full.content[0].text.encode("utf-8")) <= 8192
            assert any(i["kind"] == "unresolved" for i in full.structured_content["items"])

            invalid = await client.call_tool("git_architecture", {"package": "../bad"})
            assert invalid.is_error

    asyncio.run(exercise())
    assert project.database.read_bytes() == db_before
