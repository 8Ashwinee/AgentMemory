import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator

from ..storage import initialize_storage


@contextmanager
def _read_database(path: Path) -> Iterator[sqlite3.Connection | None]:
    if not path.exists():
        yield None
        return
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as connection:
        connection.execute("BEGIN")
        yield connection


@contextmanager
def _write_database(path: Path, *, create_parent: bool) -> Iterator[sqlite3.Connection]:
    if create_parent:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as connection:
        initialize_storage(connection)
        connection.execute("BEGIN IMMEDIATE")
        with connection:
            yield connection
