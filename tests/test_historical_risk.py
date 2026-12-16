import json

from test_git_discovery import commit, project as project
from test_preflight import populate
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.git_intelligence.decision_links.service import change
from agentmemory.git_intelligence.preflight.service import analyze
from agentmemory.git_intelligence.service import scan


def ratings(report):
    return {row["path"]: row for row in report["items"] if row["kind"] == "risk"}


def test_cli_evidence_and_independent_ratings(project, monkeypatch):
    _, removed, _ = populate(project)
    files = ["auth.py", "client.py", "auth.py"]
    assert not ratings(analyze(project, "preflight", files=files))
    before = ratings(analyze(project, "risk", files=files))
    assert before["auth.py"]["level"] == "medium"
    assert before["client.py"]["level"] == "unknown"
    change(project, action="add", error_id=1, file="auth.py")
    monkeypatch.chdir(project.directory)
    result = CliRunner().invoke(app, [
        "git", "risk", "--file", "auth.py", "--file", "client.py",
        "--db", str(project.database), "--json",
    ])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    auth = ratings(report)["auth.py"]
    assert auth["level"] == "high" and auth["changes"] == 3
    assert auth["fixes"] == auth["errors"] == auth["decisions"] == auth["reversals"] == 1
    assert ratings(report)["client.py"]["errors"] == 0
    assert any(row.get("target") == removed for row in report["items"])
    assert any(row["kind"] == "related_test" for row in report["items"])
    assert any(row["kind"] == "dependent" for row in report["items"])
    small = analyze(project, "risk", files=files, budget=1024)
    assert len(json.dumps(small, ensure_ascii=False, indent=2).encode()) <= 1024
    assert small["omitted"] > 0 and ratings(small)["auth.py"] == auth


def test_coverage_and_staleness(project):
    files = ["demo.py"]
    path = project.directory / files[0]
    path.write_text("x = 1")
    commit(project.directory, "First")
    assert ratings(analyze(project, "risk", files=files))["demo.py"]["level"] == "unknown"
    path.write_text("x = 2")
    commit(project.directory, "Second")
    scan(project)
    assert ratings(analyze(project, "risk", files=files))["demo.py"]["level"] == "low"
    assert ratings(analyze(project, "risk", files=["absent"]))["absent"]["level"] == "unknown"
    scan(project, quick=True)
    assert ratings(analyze(project, "risk", files=files))["demo.py"]["level"] == "unknown"
    scan(project, limit=1)
    assert ratings(analyze(project, "risk", files=files))["demo.py"]["level"] == "unknown"
    path.write_text("x = 3")
    commit(project.directory, "Third")
    result = analyze(project, "risk", files=files)
    assert result["state"] == "stale" and ratings(result)["demo.py"]["level"] == "unknown"


def test_rename_evidence_and_reused_path(project):
    populate(project)
    root = project.directory
    (root / "auth.py").rename(root / "login.py")
    commit(root, "Move")
    scan(project)
    report = analyze(project, "risk", files=["login.py"])
    moved = ratings(report)["login.py"]
    assert moved["level"] == "high" and moved["changes"] == 4
    assert "Separate users" not in json.dumps(report)
    assert "Recheck decision" in moved["reason"]
    (root / "auth.py").write_text("unrelated = True")
    commit(root, "Reuse")
    scan(project)
    report = analyze(project, "risk", files=["auth.py"])
    new = ratings(report)["auth.py"]
    assert new["changes"] == 1 and new["reversals"] == 0
    assert not any(row["kind"] == "inverse" for row in report["items"])


def test_review_thresholds_and_partial_history():
    from agentmemory.git_intelligence.preflight.risk import assess

    def rate(count, fixes, state="current"):
        data = {"state": state, "scope": {"quick": False, "narrowed": False}}
        rows = [
            dict(path="a", action="M" if i else "A", commit=f"{i:040x}",
                 kind="fix" if i < fixes else "change")
            for i in reversed(range(count))
        ]
        chain = dict(complete=True, stop="creation", created="0" * 40, lineage=[])
        return next(assess(data, rows, {"a": chain}, {"a": {"a"}}, [], []))

    assert rate(9, 1)["level"] == "low"
    assert rate(10, 1)["level"] == "medium"
    assert rate(9, 2)["level"] == "medium"
    assert rate(10, 2)["level"] == "high"
    assert rate(10, 2, "partial")["level"] == "unknown"


def test_isolated_clone_does_not_inherit_risk(project, tmp_path):
    from test_git_discovery import git

    from agentmemory.dashboard.data import Dashboard
    from agentmemory.project import resolve_git_project

    populate(project)
    change(project, action="add", error_id=1, file="auth.py")
    clone = tmp_path / "other"
    git(project.directory, "clone", "-q", ".", str(clone))
    other = Dashboard(clone, resolve_git_project(clone), project.database)
    scan(other)
    result = analyze(other, "risk", files=["auth.py"])
    assert ratings(result)["auth.py"]["level"] == "medium"
    assert not any(row["kind"] in {"decision", "error"} for row in result["items"])
