"""Measure eight independent questions over MCP stdio without personal sessions."""

import asyncio
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import tiktoken

from agentmemory.database.store import find_git_project_id
from agentmemory.error_memory import save_error
from agentmemory.evidence import capture_evidence
from agentmemory.git_intelligence.decision_links.service import change
from agentmemory.git_intelligence.service import scan
from agentmemory.storage import add_decision

from .git_metrics import measure, score, timings
from .git_workload import HEAD, fixture, git, public
from .run_git_context import BUDGETS
from .run_handoff import ENCODINGS, client_for


def controlled(base):
    memory = fixture(base)
    root = memory.directory
    revert = git(root, "rev-parse", "HEAD")
    target = git(root, "rev-parse", "HEAD^")
    move = git(root, "rev-parse", "HEAD~2")
    earlier = git(root, "rev-parse", "HEAD~3")
    (root / "auth.py").write_text("def scoped(user): return user")
    (root / "legacy.py").write_text("pass")
    (root / "ui" / "view.py").write_text("pass")
    (root / "pyproject.toml").write_text('[project]\nname="demo"\ndependencies=["redis"]\n')
    git(root, "add", ".")
    git(root, "commit", "-qm", "Restore Redis and isolate users")
    head = git(root, "rev-parse", "HEAD")
    scan(memory)
    before = memory.database.stat().st_size
    with closing(sqlite3.connect(memory.database)) as db, db:
        project = find_git_project_id(db, memory.scope)
        for file, title in [("auth.py", "Isolate users"), ("legacy.py", "Retire legacy endpoint")]:
            add_decision(
                db,
                project_id=project,
                title=title,
                body="Verify before editing.",
                evidence=capture_evidence(root, [Path(file)]),
            )
        save_error(db, project, "Session shared", "Key by user")
    change(memory, action="add", file="auth.py", error_id=1)
    change(memory, action="add", decision_id=1, commit=head)
    (root / "legacy.py").write_text("changed")

    def question(file):
        return ("git_preflight", {"files": [file]})

    manifest = question("pyproject.toml")
    return (
        memory,
        before,
        [
            ("isolation", question("auth.py"), {"available 1 " + head}, decisions),
            (
                "dependency",
                manifest,
                {"Added redis " + target, "Removed redis " + revert, "Added redis " + head},
                lambda rows: {r["title"] + " " + r["commit"] for r in rows if r["kind"] == "dependency"},
            ),
            (
                "revert",
                manifest,
                {revert + " " + target},
                lambda rows: {r["commit"] + " " + r["target"] for r in rows if r["kind"] == "revert"},
            ),
            (
                "renames",
                question("c.py"),
                {"a.py " + earlier, "b.py " + move},
                lambda rows: {
                    r["previous_path"] + " " + r["commit"] for r in rows if r["kind"] == "rename"
                },
            ),
            (
                "workspace",
                question("ui/view.py"),
                {"."},
                lambda rows: {r["path"] for r in rows if r["kind"] == "dependent"},
            ),
            ("stale", question("legacy.py"), {"needs_review 2"}, decisions),
            (
                "error",
                question("auth.py"),
                {"Key by user"},
                lambda rows: {r["solution"] for r in rows if r["kind"] == "error"},
            ),
        ],
    )


def decisions(rows):
    return {
        r["status"]
        + " "
        + str(r["decision_id"])
        + (" " + r["git_commit"] if r.get("git_commit") else "")
        for r in rows
        if r["kind"] == "decision"
    }


async def run():
    enc = {k: tiktoken.get_encoding(k) for k in ENCODINGS}
    output = {"commit": HEAD, "tasks": {}}
    with TemporaryDirectory() as tmp:
        os.environ.update(HOME=tmp, LOCALAPPDATA=tmp, XDG_DATA_HOME=tmp, AGENTMEMORY_USAGE="0")
        base = Path(tmp).resolve()
        real = public(base)
        git(real.directory, "checkout", "-q", "--detach", HEAD)
        scan(real)
        demo, before, questions = controlled(base)
        output["db"] = [before, demo.database.stat().st_size, real.database.stat().st_size]
        public_case = (
            "onboarding",
            ("git_onboarding", {}),
            {HEAD},
            lambda rows: {
                r["commit"]
                for r in rows
                if r.get("path") == "pyproject.toml" and r["kind"] == "manifest"
            },
        )
        for memory, tasks in [(demo, questions), (real, [public_case])]:
            async with client_for(memory.directory, memory.database) as client:
                for name, (tool, args), gold, extract in tasks:
                    results = []
                    for budget in BUDGETS:
                        times = []
                        for attempt in range(6 if budget == 8192 else 1):
                            start = perf_counter()
                            res = await client.call_tool(tool, dict(args, byte_budget=budget))
                            if attempt:
                                times.append((perf_counter() - start) * 1000)
                        assert not res.is_error, res.content
                        text = res.content[0].text
                        assert (
                            len(text.encode()) <= budget and json.loads(text) == res.structured_content
                        )
                        facts = score(gold, extract(res.structured_content["items"]))
                        assert not facts["extra"] and (budget < 8192 or not facts["missing"]), (
                            name,
                            facts,
                        )
                        results.append(dict(budget=budget, **measure(text, enc), **facts))
                        if times:
                            latency = timings(times)
                    output["tasks"][name] = {"results": results, "latency": latency}
    return output


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), indent=2))
