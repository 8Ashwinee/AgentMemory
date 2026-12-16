"""Build independent stores from a pinned public commit and a disposable history."""
import os
import subprocess
from pathlib import Path

from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.service import scan
from agentmemory.project import resolve_git_project

HEAD = "05987a25f48d8b007e9a3efa2f20ec8cf748dc1b"
SOURCE = Path(__file__).resolve().parents[1]


def git(root, *args):
    env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="file", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.check_output(["git", "-c", "user.name=Benchmark", "-c", "core.autocrlf=false",
        "-c", "user.email=bench@example.invalid", "-c", "core.hooksPath=missing-hooks", *args],
        cwd=root, env=env, timeout=45).decode("utf8").strip()


def create(base, name):
    root = base / name
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    return Dashboard(root, resolve_git_project(root), base / (name + ".db"))


def public(base):
    memory = create(base, "public")
    root = memory.directory
    git(root, "fetch", "--quiet", "--no-tags", str(SOURCE), HEAD)
    git(root, "checkout", "-q", "--detach", HEAD + "^1")
    return memory


def fixture(base):
    memory = create(base, "fixture")
    root = memory.directory
    (root / "ui").mkdir()
    (root / "ui/package.json").write_text('{"name":"ui"}')
    (root / "package.json").write_text('{"name":"web","workspaces":["ui"],"dependencies":{"ui":"workspace:*"}}')
    manifest = root / "pyproject.toml"
    manifest.write_text('[project]\nname="demo"\ndependencies=[]\n')
    (root / "a.py").write_bytes(b"import sqlite3")
    git(root, "add", ".")
    git(root, "commit", "-qm", "Seed")
    for src, dst in [("a.py", "b.py"), ("b.py", "c.py")]:
        git(root, "mv", src, dst)
        git(root, "commit", "-qm", "Move")
    manifest.write_text(manifest.read_text().replace("[]", '["redis"]'))
    git(root, "commit", "-qam", "Add Redis")
    scan(memory)
    git(root, "revert", "--no-edit", "HEAD")
    scan(memory)
    return memory
