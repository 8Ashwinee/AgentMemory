"""Only active decisions with human links or recorded evidence can carry advice."""

import json
from collections import defaultdict

from ...storage import get_decision
from ..cache import exists
from ..decision_links.service import commit_id
from ..reader import ScanError, allowed
from ..service import _confirmed


def linked(db, project, checkout, rows, paths, *, record=None, commit=None, include_all=False):
    files, commits, errors = (defaultdict(set) for _ in range(3))
    pending = set()
    by_commit = defaultdict(set)
    for row in rows:
        if row.get("date") is not None:
            by_commit[row["commit"]].add(row["path"])
        if row.get("decision"):
            files[row["decision"]].add(row["path"])
            commits[row["decision"]].add(row["commit"])
    for key, oid, sources in db.execute(
        """SELECT decision_id,git_commit,sources
            FROM decision_evidence WHERE project_id=? AND revision_number=0""",
        (project,),
    ):
        files[key].update(p for p, _ in json.loads(sources) if allowed(p))
        commits[key].add(oid)
    manual = defaultdict(set)
    if exists(db, "decision_commit_links"):
        for table, column, target in (
            ("decision_commit_links", "commit_id", manual),
            ("decision_error_links", "error_id", errors),
        ):
            for key, value, flag in db.execute(
                f"SELECT decision_id,{column},pending FROM {table} WHERE project=? AND revision=0",
                (project,),
            ):
                target[key].add(value)
                if flag:
                    pending.add(key)
        for key, oids in manual.items():
            commits[key].update(oids)
            # A multi-file commit must not broaden a narrower explicit file link.
            if not files[key]:
                for oid in oids:
                    files[key].update(by_commit[oid])
    active = db.execute(
        """SELECT id FROM decisions d WHERE project_id=? AND NOT EXISTS
        (SELECT 1 FROM decision_archives a WHERE a.project_id=d.project_id AND a.decision_id=d.id)
        ORDER BY id DESC""",
        (project,),
    )
    for (key,) in active:
        if record and record != key or commit and commit not in commits[key]:
            continue
        if paths and not paths.intersection(files[key]):
            continue
        if not include_all and not paths and not (files[key] or commits[key] or errors[key]):
            continue
        item = _confirmed(db, project, key, checkout)
        reasons = list(item.get("review_reasons", []))
        if key in pending:
            reasons.append("Reconfirm links after decision revision.")
        for oid in manual[key]:
            if oid not in by_commit and oid != checkout.commit:
                try:
                    commit_id(checkout, oid)
                except (ScanError, OSError):
                    reasons.append("Linked commit unavailable or outside current history.")
                    break
        if reasons:
            item = {"decision_id": key, "status": "needs_review", "review_reasons": reasons}
        revision = get_decision(db, project, key, include_revision=True)["revision"]
        yield dict(
            kind="decision",
            basis="confirmed",
            revision=revision,
            files=sorted(files[key]),
            commits=sorted(commits[key]),
            manual_commits=sorted(manual[key]),
            error_ids=sorted(errors[key]),
            **item,
        )
