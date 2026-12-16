"""Restrict dashboard requests to a saved checkpoint in the bound project."""
import re
from ..git_intelligence.session_changes import session_changes


def checkpoint_changes(memory, fields):
    key = fields.get("checkpoint_id")
    if set(fields) != {"checkpoint_id"} or not isinstance(key, str) or not re.fullmatch("[0-9a-f]{32}", key):
        raise ValueError("Invalid checkpoint.")
    return session_changes(memory, checkpoint_id=key)
