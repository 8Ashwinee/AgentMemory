"""Use fast-import to generate local history without thousands of Git invocations."""

import json
import subprocess
import tempfile
import tracemalloc
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.service import report, scan
from agentmemory.git_intelligence.summary import summary
from agentmemory.project import resolve_git_project


def history(root, start, end):
    stream = bytearray()
    for n in range(start, end):
        content = f"import sqlite3\nrevision = {n}\n"
        stream.extend(
            f"commit refs/heads/main\ncommitter Demo <demo@example.org> {1700000000 + n} +0000\n"
            f"data 6\nupdate\n".encode()
        )
        if start and n == start:
            stream.extend(b"from refs/heads/main^0\n")
        stream.extend(f"M 100644 inline cache.py\ndata {len(content)}\n{content}\n\n".encode())
    subprocess.run(["git", "fast-import", "--quiet"], cwd=root, input=stream, check=True)


def measure(memory, n, phase, limit):
    db = memory.database
    size = db.stat().st_size if db.exists() else 0
    processes = 0
    original = subprocess.Popen

    def counted(*args, **kwargs):
        nonlocal processes
        processes += 1
        return original(*args, **kwargs)

    with patch.object(subprocess, "Popen", counted):
        tracemalloc.start()
        t = perf_counter()
        run = scan(memory, limit=limit)
        elapsed = perf_counter() - t
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    reply = summary(memory, budget=8192)
    print(
        json.dumps(
            dict(
                total=n,
                phase=phase,
                window=run["commits"],
                seconds=round(elapsed, 3),
                peak_mib=round(peak / 2**20, 2),
                calls=processes,
                growth=db.stat().st_size - size,
                findings=run["count"],
                response=len(json.dumps(reply, indent=2).encode()),
                **run["metrics"],
            )
        ),
        flush=True,
    )
    return report(memory)["items"]


def run(n):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve() / "demo"
        subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
        history(root, 0, n)
        memory = Dashboard(root, resolve_git_project(root), root.parent / "cache.db")
        cold = measure(memory, n, "cold", 200)
        assert cold == measure(memory, n, "warm", 200)
        history(root, n, n + 1)
        delta = measure(memory, n + 1, "delta", 200)
        fresh = Dashboard(root, memory.scope, root.parent / "fresh.db")
        scan(fresh)
        assert [{k: v for k, v in row.items() if k != "id"} for row in delta] == [
            {k: v for k, v in row.items() if k != "id"} for row in report(fresh)["items"]
        ]
        wide = measure(memory, n + 1, "wide", 1000)
        assert sum(row["kind"] == "change" for row in wide) == min(n + 1, 1000)


if __name__ == "__main__":
    for count in (100, 1000, 10000):
        run(count)
