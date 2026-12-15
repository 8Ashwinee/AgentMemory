import json

from test_git_discovery import commit, git
from test_git_discovery import project as project
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.git_intelligence import local
from agentmemory.git_intelligence.reader import MAX_FILE
from agentmemory.git_intelligence.scan import options
from agentmemory.git_intelligence.service import report, scan


def baseline(root):
    (root / "base.py").write_bytes(b"pass")
    return commit(root, "Initial")


def test_preview_uses_index_only_for_new_paths(project, monkeypatch):
    root = project.directory
    baseline(root)
    monkeypatch.chdir(root)
    module = root / "new file.py"
    module.write_bytes(b"import staged_module")
    git(root, "add", module.name)
    module.write_bytes(b"import later_edit")
    (root / "base.py").write_bytes(b"import working_edit")
    (root / "untracked.py").write_bytes(b"import untracked")
    result = CliRunner().invoke(
        app, ["git", "scan", "--uncommitted", "--json", "--db", str(project.database)]
    )
    assert result.exit_code == 0, result.output
    assert [(r["path"], r["change"], r["imports"]) for r in json.loads(result.output)["items"]] == [
        ("base.py", "Uncommitted", ["working_edit"]),
        ("new file.py", "Staged addition", ["staged_module"]),
    ]
    assert not project.database.exists()
    scan(project)
    assert module.name not in str(report(project))
    assert b"staged_module" not in project.database.read_bytes()
    git(root, "reset", "-q", "HEAD", "--", module.name)
    git(root, "add", "-N", module.name)
    assert module.name not in str(local.local_changes(project, options()))


def test_staged_scope_and_modes(project):
    root = project.directory
    head = baseline(root)
    (root / "src/skip").mkdir(parents=True)
    for path in ["src/a.py", "src/b.py", "src/skip/c.py", "outside.py", "src/.env"]:
        (root / path).write_bytes(b"import sample")
    (root / "src/package.json").write_bytes(b"{}")
    (root / "src/large.py").write_bytes(b"x" * (MAX_FILE + 1))
    git(root, "add", "-f", ".")
    blob = git(root, "rev-parse", ":src/a.py")
    git(root, "update-index", "--add", "--cacheinfo", f"120000,{blob},src/link.py")
    git(root, "update-index", "--add", "--cacheinfo", f"160000,{head},src/sub")

    def preview(quick):
        config = options(prefix="src", exclude="src/skip", quick=quick)
        return [row["path"] for row in local.local_changes(project, config)["items"]]

    assert preview(False) == ["src/a.py", "src/b.py", "src/package.json"]
    assert preview(True) == ["src/package.json"]


def test_staged_files_share_limits_with_head(project, monkeypatch):
    root = project.directory
    baseline(root)
    (root / "add.py").write_bytes(b"pass")
    git(root, "add", "add.py")
    monkeypatch.setattr(local, "MAX_TOTAL", 7)
    result = local.local_changes(project, options())
    assert not result["items"] and "Missing or oversized blobs" in result["gaps"]
    monkeypatch.setattr(local, "MAX_FILES", 1)
    result = local.local_changes(project, options())
    assert not result["items"] and "File count limit" in result["gaps"]
