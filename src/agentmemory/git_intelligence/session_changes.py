"""Bounded net changes from a stored checkpoint. No caller-supplied Git revisions."""
import re
import subprocess
from time import monotonic

from .._mcp.database import _read_database
from ..checkpoints import find_checkpoint
from ..database.store import find_git_project_id
from .history import changes
from .impact import affected
from .reader import Reader, ScanError
from .scan import context


def compare_commit(checkout, start, db, project, limit=20):
    if not start:
        return dict(state="no_commit", message="This checkpoint has no Git commit.")
    if not checkout or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", start):
        return dict(state="unavailable", message="Cannot verify local history.")
    head = checkout.commit
    reader = Reader(checkout.root)
    reader.deadline = monotonic() + 8
    files = []
    count = 0
    try:
        if start != head:
            counts = reader.git("rev-list", "--left-right", "--count", f"{start}...{head}", "--")
            behind, count = map(int, counts.split())
            if behind:
                shallow = reader.git("rev-parse", "--is-shallow-repository").strip() == b"true"
                if shallow:
                    return dict(state="incomplete", message="Shallow history cannot confirm ancestry.")
                return dict(state="diverged", message="Checkpoint is outside the current history.")
            raw = reader.git("diff-tree", "-r", "--raw", "--no-abbrev", "--find-renames=100%",
                             "--no-ext-diff", "--no-textconv", "-z", start, head, "--", cap=4 << 20)
            files = changes(raw.split(b"\0"), reader, "", "")
    except (ScanError, OSError, subprocess.TimeoutExpired):
        return dict(state="unavailable", message="Missing history or local comparison limit reached.")
    totals = dict(added=0, modified=0, deleted=0, renamed=0)
    paths, items = set(), []
    for file in files:
        change = {"A": "added", "D": "deleted", "R": "renamed"}.get(file["action"][0], "modified")
        totals[change] += 1
        paths.update((file["path"], file["previous"]))
        if len(items) < limit:
            item = dict(path=file["path"], change=change)
            if change == "renamed":
                item["previous"] = file["previous"]
            items.append(item)
    ids = affected(db, project, paths)
    return dict(state="partial" if reader.gaps else "available", head=head, commit_count=count,
                changed_files=len(files), **totals, affected_decision_ids=ids[:limit],
                affected_count=len(ids), items=items, gaps=sorted(reader.gaps),
                truncated=max(len(files), len(ids)) > limit)


def session_changes(memory, *, checkpoint_id=None, session_id=None, limit=20):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ScanError("Use a limit from 1 to 100.")
    if isinstance(memory.scope, str):
        return dict(state="named", message="Git changes require a worktree.")
    checkout = context(memory)[0]
    with _read_database(memory.database) as db:
        project = find_git_project_id(db, memory.scope) if db else None
        checkpoint = find_checkpoint(db, project, checkpoint_id=checkpoint_id,
                                     session_id=session_id) if project else None
        if not checkpoint:
            raise ScanError("Checkpoint not found.")
        result = compare_commit(checkout, checkpoint.git_commit, db, project, limit)
    if context(memory)[0] != checkout:
        raise ScanError("Checkout changed. Retry the comparison.")
    return result
