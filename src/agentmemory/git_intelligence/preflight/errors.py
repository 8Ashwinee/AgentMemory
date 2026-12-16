from collections import defaultdict

from ..cache import exists


def related_errors(db, project, rows, paths, decisions, include_all=False):
    sources = defaultdict(set)
    for r in rows:
        if r.get("error"):
            sources[r["error"]].add(r["path"])
    if exists(db, "error_file_links"):
        for key, path in db.execute(
            "SELECT error_id,path FROM error_file_links WHERE project=?", (project,)
        ):
            sources[key].add(path)
    links = defaultdict(list)
    for decision in decisions:
        if decision["status"] == "available":
            for key in decision["error_ids"]:
                links[key].append(decision["decision_id"])
    if exists(db, "error_memory"):
        for key, error, solution in db.execute(
            "SELECT id,error,solution FROM error_memory WHERE project_id=? ORDER BY id DESC", (project,)
        ):
            if key in links or sources[key].intersection(paths) or include_all:
                yield {
                    "kind": "error",
                    "error_id": key,
                    "error": error,
                    "solution": solution,
                    "files": sorted(sources[key]),
                    "decisions": links[key],
                    "basis": "confirmed",
                }
