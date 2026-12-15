"""Five fixed questions, checked against real local scan output on synthetic data."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.service import scan
from agentmemory.git_intelligence.summary import summary
from agentmemory.project import resolve_git_project


def run():
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "demo"
        root.mkdir()

        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Demo",
                    "-c",
                    "user.email=demo@example.org",
                    "-c",
                    "commit.gpgsign=false",
                    "-c",
                    "core.autocrlf=false",
                    *args,
                ],
                cwd=root,
            )

        git("init", "-q")
        (root / "cache.py").write_text(
            'import sqlite3\ndef main():\n    return sqlite3.connect(":memory:")\n'
        )
        (root / "test_cache.py").write_text("import cache\n\ndef test_open():\n    cache.main().close()\n")
        p = root / "pyproject.toml"
        p.write_text('[project.scripts]\ncache="cache:main"\n')
        git("add", ".")
        git("commit", "-qm", "feat: cache")
        p.write_text(p.read_text() + '[project]\ndependencies=["redis"]\n')
        git("commit", "-qam", "feat: add redis")
        git("revert", "--no-edit", "HEAD")
        memory = Dashboard(root, resolve_git_project(root), Path(tmp) / "memory.db")
        scan(memory)
        answer = summary(memory, budget=8192)
        rows = answer["items"]
        actual = {
            "store": {x for r in rows if r["path"] == "cache.py" for x in r.get("imports", [])},
            "entry": {x for r in rows for x in r.get("entries", [])},
            "removed": {
                r["dependency"]
                for r in rows
                if r["kind"] == "dependency"
                and r["title"].startswith("Removed ")
                and r["in_head_manifest"] is False
            },
            "tests": {r["path"] for r in rows if r.get("other") == "cache.py" and r["kind"] == "import"},
            "reason": {r["reason"] for r in rows if r["kind"] == "revert" and r["inverse_in_scope"]},
        }
        expected = dict(
            store={"sqlite3"},
            entry={"cache:main"},
            removed={"redis"},
            tests={"test_cache.py"},
            reason={"Reason unknown"},
        )
        raw = git("log", "-p", "--format=%H %s%n%b") + b"".join(
            git("show", f"HEAD:{name}") for name in ("pyproject.toml", "cache.py", "test_cache.py")
        )
        print(
            dict(
                raw=len(raw),
                summary=len(json.dumps(answer, indent=2).encode()),
                omitted=answer["omitted"],
                extra=sum(len(actual[k] - v) for k, v in expected.items()),
                missed=sum(len(v - actual[k]) for k, v in expected.items()),
            )
        )
        assert expected == actual, actual


if __name__ == "__main__":
    run()
