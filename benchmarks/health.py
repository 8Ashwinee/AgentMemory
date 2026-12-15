"""Run with uv run python benchmarks/health.py. Uses only synthetic temporary data."""

import json
import sqlite3
import tracemalloc
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from agentmemory.dashboard.data import Dashboard
from agentmemory.health.analyzer import analyze
from agentmemory.storage import initialize_storage


def rows(size):
    for index in range(size):
        key = index - 1 if index % 20 == 1 else index
        yield "sample", f"Decision service{key} route{key}", (
            f"Store event{key} in table{key} with policy{key} for tenant{key % 100} revision{index}")


def measure(size):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "health.db"
        with closing(sqlite3.connect(path)) as db, db:
            initialize_storage(db)
            db.executemany("INSERT INTO decisions(project_id,title,body) VALUES (?,?,?)", rows(size))
        tracemalloc.start()
        start = perf_counter()
        report = analyze(Dashboard(path.parent, "sample", path))
        elapsed = perf_counter() - start
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        check = next(item for item in report["checks"] if item["code"] == "similarity")
        assert check["complete"] and check["count"] == size // 20
        print(json.dumps(dict(records=size, seconds=round(elapsed, 3), peak_mib=round(peak/2**20, 2),
                              candidates=check["candidates"], matches=check["count"])))


if __name__ == "__main__":
    for size in (100, 1000, 10000):
        measure(size)
