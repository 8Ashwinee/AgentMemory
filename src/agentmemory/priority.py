"""Give recent handoff references a bounded boost within relevant results."""

import json
import sqlite3
from collections import Counter


def priorities(connection: sqlite3.Connection, project: str) -> Counter[int]:
    scores = Counter()
    if not connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='session_checkpoints'"
    ).fetchone():
        return scores
    rows = connection.execute(
        "SELECT payload FROM session_checkpoints WHERE project_id = ? ORDER BY sequence DESC LIMIT 20",
        (project,),
    )
    for index, (payload,) in enumerate(rows):
        for decision_id in set(json.loads(payload)["decision_ids"]):
            scores[decision_id] += 20 - index
    return scores


def prioritize[T](items: list[T], scores: Counter[int], get_id) -> list[T]:
    if not scores:
        return items

    def rank(pair):
        index, item = pair
        score = scores[get_id(item)]
        return index - min(score / 10, 3), -score

    return [item for _, item in sorted(enumerate(items), key=rank)]
