"""Manual evidence writes. No Git expressions or user-supplied refs."""

import re

from ..._mcp.database import _write_database
from ...database.store import find_git_project_id
from ...storage import get_decision
from ..reader import Reader, ScanError, allowed
from ..scan import context


def commit_id(checkout, value):
    if not isinstance(value, str) or not re.fullmatch("[a-fA-F0-9]{7,64}", value):
        raise ScanError("Use a commit hash of at least seven characters.")
    reader = Reader(checkout.root)
    oid = reader.git("rev-parse", "--verify", value + "^{commit}").decode().strip()
    if not oid.startswith(value.lower()):
        raise ScanError("Commit reference must match the object hash.")
    reader.git("merge-base", "--is-ancestor", oid, checkout.commit)
    return oid


def change(memory, *, action, decision_id=None, error_id=None, commit=None, file=None, revision=None):
    if action not in ("add", "remove"):
        raise ScanError("Choose add or remove.")
    for number in (decision_id, error_id, revision):
        if number is not None and (type(number) is not int or not 0 < number < 2**63):
            raise ScanError("Invalid record number.")
    if sum(x is not None for x in (file, commit, error_id)) != (2 if file is not None else 1):
        raise ScanError("Choose one link.")
    checkout = context(memory)[0]
    if not checkout:
        raise ScanError("A checkout is required.")
    if file is not None:
        if not error_id or decision_id or not allowed(file):
            raise ScanError("Choose an error and a safe relative path.")
    elif not decision_id:
        raise ScanError("Choose an active decision.")
    if commit is not None:
        if (
            action == "remove"
            and isinstance(commit, str)
            and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", commit)
        ):
            pass  # An unreachable historical link must still be removable.
        else:
            commit = commit_id(checkout, commit)
    with _write_database(memory.database, create_parent=False) as db:
        project = find_git_project_id(db, memory.scope)
        if not project:
            raise ScanError("Project not found.")
        if (
            error_id
            and not db.execute(
                "SELECT 1 FROM error_memory WHERE project_id=? AND id=?", (project, error_id)
            ).fetchone()
        ):
            raise ScanError("Error not found.")
        if decision_id:
            row = get_decision(db, project, decision_id, include_revision=True)
            if not row or revision is not None and row["revision"] != revision:
                raise ScanError("Decision unavailable or changed. Refresh first.")
            table, key = (
                ("decision_commit_links", "commit_id")
                if commit
                else ("decision_error_links", "error_id")
            )
            args = (project, decision_id, 0, commit or error_id)
            if action == "add":
                db.execute(
                    f"INSERT INTO {table} VALUES (?,?,?,?,0) ON CONFLICT DO UPDATE SET pending=0", args
                )
            else:
                db.execute(
                    f"DELETE FROM {table} WHERE project=? AND decision_id=? AND revision=? AND {key}=?",
                    args,
                )
        elif action == "add":
            db.execute(
                "INSERT OR IGNORE INTO error_file_links VALUES (?,?,?)", (project, error_id, file)
            )
        else:
            db.execute(
                "DELETE FROM error_file_links WHERE project=? AND error_id=? AND path=?",
                (project, error_id, file),
            )
        if context(memory)[0] != checkout:
            raise ScanError("Checkout changed. Retry.")
    return {
        "action": action,
        "decision_id": decision_id,
        "error_id": error_id,
        "commit": commit,
        "file": file,
    }
