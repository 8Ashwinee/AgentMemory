"""Suggest related active decisions without changing stored records."""

import re
import sqlite3
import unicodedata

from .storage import get_decision, list_search_documents


def _words(title: str, body: str) -> set[str]:
    text = unicodedata.normalize("NFKC", title + " " + body).casefold()
    return set(re.findall(r"[^\W_]+", text))


def similar_decisions(connection: sqlite3.Connection, project: str, decision_id: int):
    current = get_decision(connection, project, decision_id)
    if current is None:
        raise LookupError("Decision not found.")
    target = _words(current["title"], current["body"])
    matches = []
    for other_id, title, body in list_search_documents(connection, project, archived=False):
        if other_id == decision_id:
            continue
        words = _words(title, body)
        common = len(target & words)
        if common < 2:
            continue
        score = 2 * common / (len(target) + len(words))
        if score >= 0.7:
            matches.append(dict(id=str(other_id), title=title, score=round(score * 100)))
    return sorted(matches, key=lambda item: (-item["score"], int(item["id"])))[:5]
