import shutil
import sqlite3
import subprocess
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.project import default_database_path


def git(directory, *args):
    return subprocess.run(
        ["git", *args], cwd=directory, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def git_worktrees(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("Git is required for worktree integration tests.")

    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "--quiet")
    git(
        origin, "-c", "user.name=AgentMemory Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "--allow-empty", "-m", "Initial commit",
    )
    first = tmp_path / "primary clone"
    other = tmp_path / "independent clone"
    linked = tmp_path / "linked worktree"
    git(tmp_path, "clone", "--quiet", str(origin), str(first))
    git(tmp_path, "clone", "--quiet", str(origin), str(other))
    git(first, "worktree", "add", "--quiet", "--detach", str(linked))
    assert git(first, "remote", "get-url", "origin") == git(other, "remote", "get-url", "origin")
    return first, linked, other


def test_git_project_shares_worktree_memory_and_isolates_clones(
    tmp_path, monkeypatch, git_worktrees
):
    first, linked, other = git_worktrees
    app_data = tmp_path / "user-data"
    monkeypatch.setenv("LOCALAPPDATA", str(app_data))
    monkeypatch.setenv("XDG_DATA_HOME", str(app_data))
    monkeypatch.setenv("HOME", str(app_data))
    monkeypatch.delenv("AGENTMEMORY_DB", raising=False)
    runner = CliRunner()

    def invoke(directory, *args, code=0):
        monkeypatch.chdir(directory)
        result = runner.invoke(app, list(args))
        assert result.exit_code == code, (result.output, result.exception)
        return result.output

    assert invoke(first, "add", "--title", "Use SQLite", "--body", "Primary memory").strip() == (
        "Saved decision 1"
    )
    subdirectory = linked / "nested folder"
    subdirectory.mkdir()
    assert invoke(subdirectory, "get", "--id", "1").splitlines() == [
        "Use SQLite", "Primary memory"
    ]

    # Git environment overrides must not make an independent checkout share memory.
    monkeypatch.setenv("GIT_DIR", str(first / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(first))
    assert invoke(other, "get", "--id", "1", code=1).strip() == "Decision not found."
    assert invoke(other, "search", "--query", "SQLite").strip() == "No matching decisions."
    assert invoke(other, "history", "--id", "1", code=1).strip() == "Decision not found."
    assert invoke(other, "archive", "--id", "1", code=1).strip() == "Decision not found."
    assert invoke(
        other, "update", "--id", "1", "--title", "Denied", "--body", "Denied", code=1
    ).strip() == "Decision not found."
    with closing(sqlite3.connect(default_database_path())) as connection:
        assert connection.execute("SELECT COUNT(*) FROM git_projects").fetchone() == (1,)

    invoke(other, "add", "--title", "Use SQLite there", "--body", "Clone memory")
    assert invoke(other, "search", "--query", "SQLite").splitlines() == [
        "2: Use SQLite there", "Clone memory"
    ]

    invoke(linked, "update", "--id", "1", "--title", "New SQLite", "--body", "Updated")
    assert invoke(first, "search", "--query", "SQLite").splitlines() == [
        "1: New SQLite", "Updated"
    ]
    invoke(linked, "archive", "--id", "1")
    assert invoke(first, "get", "--id", "1", code=1).strip() == "Decision not found."
    assert invoke(first, "history", "--id", "1").splitlines() == [
        "Revision 1: Use SQLite", "Primary memory"
    ]
    assert invoke(first, "search", "--query", "SQLite").strip() == "No matching decisions."


def test_non_git_directory_can_use_existing_named_project(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("Git is required to distinguish a non-Git directory from missing Git.")
    monkeypatch.chdir(tmp_path)
    db_path = tmp_path / "named.sqlite3"
    monkeypatch.setenv("AGENTMEMORY_DB", str(db_path))
    runner = CliRunner()

    add = ["add", "--title", "Manual project", "--body", "Manual memory"]
    result = runner.invoke(app, add)
    assert result.exit_code == 1
    assert "Git worktree" in result.output
    assert not db_path.exists()

    result = runner.invoke(app, [*add, "--project", "project-a"])
    assert result.exit_code == 0, (result.output, result.exception)
    result = runner.invoke(app, ["get", "--project", "project-a", "--id", "1"])
    assert result.exit_code == 0
    assert result.output.splitlines() == ["Manual project", "Manual memory"]


def test_recloning_at_the_same_path_does_not_inherit_memory(tmp_path, monkeypatch, git_worktrees):
    _, _, checkout = git_worktrees
    db_path = tmp_path / "shared.sqlite3"
    runner = CliRunner()
    monkeypatch.chdir(checkout)
    result = runner.invoke(
        app,
        ["add", "--db", str(db_path), "--title", "Prior checkout", "--body", "Old memory"],
    )
    assert result.exit_code == 0, (result.output, result.exception)

    monkeypatch.chdir(tmp_path)
    checkout.rename(tmp_path / "old checkout")
    git(tmp_path, "clone", "--quiet", str(tmp_path / "origin"), str(checkout))
    monkeypatch.chdir(checkout)

    result = runner.invoke(app, ["get", "--db", str(db_path), "--id", "1"])
    assert result.exit_code == 1
    assert result.output.strip() == "Decision not found."


def test_evidence_tracks_file_changes_and_revision_history(tmp_path, monkeypatch, git_worktrees):
    first, linked, other = git_worktrees
    monkeypatch.chdir(first)
    runner = CliRunner()
    db = str(tmp_path / "evidence.sqlite3")
    (first / "docs").mkdir()
    source = first / "docs" / "data model.txt"
    source.write_text("original evidence", encoding="utf-8")
    config = first / "config.txt"
    config.write_text("original config", encoding="utf-8")

    git(first, "add", "--", "docs/data model.txt", "config.txt")
    git(
        first, "-c", "user.name=AgentMemory Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "-m", "Record sources",
    )
    commit = git(first, "rev-parse", "HEAD")
    git(linked, "switch", "--quiet", "--detach", commit)

    def invoke(command, *options, code=0):
        result = runner.invoke(app, [command, "--db", db, *options])
        assert result.exit_code == code, (result.output, result.exception)
        return result.output

    monkeypatch.chdir(first / "docs")
    invoke("add", "--title", "Use SQLite", "--body", "Previously chosen storage",
           "--evidence", "data model.txt")
    monkeypatch.chdir(linked)
    assert "Evidence verified." in invoke("get", "--id", "1")
    assert f"Git commit: {commit}" in invoke("get", "--id", "1")
    assert "Previously chosen storage" in invoke("search", "--query", "SQLite")

    linked_source = linked / "docs" / "data model.txt"
    linked_source.write_text("changed evidence", encoding="utf-8")
    details = invoke("get", "--id", "1")
    assert "Needs review: Source file changed: 'docs/data model.txt'." in details
    assert "Previously chosen storage" in details
    search = invoke("search", "--query", "SQLite")
    assert "1: Needs review. Source file changed:" in search
    assert "Previously chosen storage" not in search
    assert "Use SQLite" not in search

    invoke("update", "--id", "1", "--title", "Use SQLite", "--body", "Still pending review")
    assert "Needs review:" in invoke("get", "--id", "1")
    invoke(
        "update", "--id", "1", "--title", "Use SQLite", "--body", "Rechecked storage",
        "--evidence", "docs/data model.txt", "--evidence", "config.txt",
    )
    assert "Evidence verified." in invoke("get", "--id", "1")
    assert "Rechecked storage" in invoke("search", "--query", "SQLite")

    history = invoke("history", "--id", "1")
    assert "Revision 1: Use SQLite" in history
    assert "Previously chosen storage" in history
    assert history.count(f"Git commit: {commit}") == 2

    (linked / "config.txt").unlink()
    assert "Source file missing: 'config.txt'." in invoke("get", "--id", "1")

    monkeypatch.chdir(first)
    assert "Source file changed: 'docs/data model.txt'." in invoke("get", "--id", "1")
    monkeypatch.chdir(other)
    assert invoke("get", "--id", "1", code=1).strip() == "Decision not found."


def test_evidence_rejects_outside_paths_and_flags_unrelated_git_history(
    tmp_path, monkeypatch, git_worktrees
):
    first, linked, _ = git_worktrees
    source = first / "source.txt"
    source.write_text("same contents", encoding="utf-8")
    secret = tmp_path / "outside.txt"
    secret.write_text("outside the worktree", encoding="utf-8")
    runner = CliRunner()
    db = tmp_path / "evidence.sqlite3"
    args = ["add", "--db", str(db), "--title", "Decision", "--body", "Rationale", "--evidence"]
    monkeypatch.chdir(first)
    result = runner.invoke(app, [*args, "../outside.txt"])
    assert result.exit_code == 2
    assert "Cannot capture evidence" in result.output
    assert not db.exists()

    commit_args = [
        "-c", "user.name=AgentMemory Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=missing-hooks",
        "commit", "--quiet", "--allow-empty", "-m",
    ]
    git(first, *commit_args, "First branch")
    result = runner.invoke(app, [*args, "source.txt"])
    assert result.exit_code == 0, (result.output, result.exception)

    (linked / "source.txt").write_text("same contents", encoding="utf-8")
    git(linked, *commit_args, "Separate branch")
    monkeypatch.chdir(linked)
    result = runner.invoke(app, ["get", "--db", str(db), "--id", "1"])
    assert result.exit_code == 0, (result.output, result.exception)
    assert "Recorded commit is outside the current Git history." in result.output
    assert "Source file changed" not in result.output
