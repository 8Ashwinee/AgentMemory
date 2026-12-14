import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

from agentmemory.database.store import createDecision
from agentmemory.evidence import DecisionEvidence
from agentmemory.storage import (
    add_decision,
    archive_decision,
    get_decision,
    initialize_storage,
    list_decision_revisions,
    search_decisions,
    update_decision,
)


def test_exact_match_includes_project_text_git_evidence_and_position():
    request = {"project_id": "project-a", "title": "Keep SQLite", "body": "Keep data local."}
    sources = (("a.txt", "1" * 64), ("b.txt", "2" * 64))
    evidence = DecisionEvidence("a" * 40, sources)
    with closing(sqlite3.connect(":memory:")) as connection, connection:
        initialize_storage(connection)
        first = add_decision(connection, **request, evidence=evidence, decision_key="Backend", decision_value="Local DB")
        repeated = add_decision(
            connection, **request, evidence=DecisionEvidence(evidence.commit, sources[::-1]),
            decision_key="backend", decision_value=" local  DB ",
        )
        assert repeated == first

        variants = [
            {"project_id": "project-b"}, {"title": "Keep sqlite"}, {"body": "Keep data local. "},
            {"decision_value": "remote db"}, {"decision_key": "other"},
            {"decision_key": None, "decision_value": None}, {"evidence": None},
            {"evidence": DecisionEvidence("b" * 40, sources)},
            {"evidence": DecisionEvidence(evidence.commit, sources[:1])},
            {"evidence": DecisionEvidence(evidence.commit, (("a.txt", "3" * 64), sources[1]))},
        ]
        original = {**request, "evidence": evidence, "decision_key": "backend", "decision_value": "local db"}
        distinct = {add_decision(connection, **(original | variant)) for variant in variants}
        assert first not in distinct
        assert len(distinct) == len(variants)


def test_exact_match_preserves_revisions_and_legacy_duplicates():
    original = {"project_id": "project-a", "title": "Keep SQLite", "body": "Initial rationale."}
    current = original | {"body": "Updated rationale."}
    with closing(sqlite3.connect(":memory:")) as connection, connection:
        initialize_storage(connection)
        first = add_decision(connection, **original)
        update_decision(connection, **current, decision_id=first)
        # The old write path could already have created an identical, independent record.
        legacy = createDecision(connection, **current)
        assert add_decision(connection, **current) == first
        assert list_decision_revisions(connection, "project-a", first) == [
            {"revision_number": 1, "title": original["title"], "body": original["body"]},
        ]
        archive_decision(connection, project_id="project-a", decision_id=first)
        assert add_decision(connection, **current) == legacy
        archive_decision(connection, project_id="project-a", decision_id=legacy)
        newest = add_decision(connection, **current)
        assert newest not in (first, legacy)
        assert get_decision(connection, "project-a", first, archived=True) is not None
        assert get_decision(connection, "project-a", legacy, archived=True) is not None
        matches = search_decisions(connection, project_id="project-a", query="SQLite", limit=10)
        assert [item["id"] for item in matches] == [newest]


def test_concurrent_exact_saves_share_one_id(tmp_path):
    database = tmp_path / "memory.sqlite3"
    with closing(sqlite3.connect(database)) as connection:
        initialize_storage(connection)
    ready = Barrier(2, timeout=5)

    def save():
        with closing(sqlite3.connect(database)) as connection, connection:
            ready.wait()
            return add_decision(connection, project_id="project-a", title="Keep SQLite", body="Local data.")

    with ThreadPoolExecutor(max_workers=2) as workers:
        first, second = workers.submit(save), workers.submit(save)
        assert first.result() == second.result() == 1
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT id FROM decisions").fetchall() == [(1,)]
