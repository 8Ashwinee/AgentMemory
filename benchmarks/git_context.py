"""Deterministic evidence questions. No model calls and no personal session input."""
from .git_workload import git


def cases(memory, real, key=None):
    root = memory.directory
    if real:
        changed = git(root, "diff", "--name-only", "HEAD^1", "HEAD")
        commits = git(root, "rev-list", "--count", "HEAD^1..HEAD")
        args = "session_resume", {"request": {"checkpoint_id":key, "include_changes":True}}
        yield "changes", args, changed+"\n"+commits, {commits, "pyproject.toml"}, lambda r: (
            {str(r["changes"]["commit_count"])} if "commit_count" in r["changes"] else set()
        ) | {i["path"] for i in r["changes"].get("items",[]) if i["path"]=="pyproject.toml"}
        yield "impact", args, changed+"\nEvidence #1 pyproject.toml", {"1"}, lambda r: {
            str(i) for i in r["changes"].get("affected_decision_ids", [])}
        yield "absent", ("git_explain", {"file":"absent-fixture.py"}), git(
            root,"log","--oneline","--","absent-fixture.py"), set(), lambda r: {i["path"] for i in r["items"]}
        return
    head = git(root, "rev-parse", "HEAD")
    parent = git(root, "rev-parse", "HEAD^")
    manifest = "pyproject.toml"
    yield "dependencies", ("git_findings",{"kind":"dependency"}), git(
        root,"log","-p","--format=%H","--",manifest,"package.json"), {
            "Added ui "+git(root,"rev-parse","HEAD~4"),"Added redis "+parent,"Removed redis "+head}, lambda r: {
            i["title"]+" "+i["commit"] for i in r["items"]}
    yield "rename", ("git_explain",{"file":"c.py"}), git(
        root,"log","--follow","--name-status","--format=%H","--","c.py"), {
            "b.py "+git(root,"rev-parse","HEAD~2"), "a.py "+git(root,"rev-parse","HEAD~3")
        }, lambda r: {i["previous_path"]+" "+i["commit"] for i in r.get("lineage",[])}
    yield "package", ("git_findings",{"kind":"package_edge","package":"."}), git(
        root,"show","HEAD:package.json","HEAD:ui/package.json"), {"ui"}, lambda r: {
            i["target"] for i in r["items"]}
    yield "reason", ("git_findings",{"kind":"revert"}), git(
        root,"log","-1","--format=%H %B"), {"Reason unknown "+head}, lambda r: {
            i["reason"]+" "+i["commit"] for i in r["items"]}
    yield "comparison", None, git(root,"diff","HEAD^","HEAD","--",manifest), {
        "changed "+manifest,"Removed redis "+head}, lambda r: {
        "changed "+i["path"] for i in r["items"] if i["kind"]=="manifest" and i["change"]=="changed"
    } | {i["title"]+" "+i["commit"] for i in r["items"] if i["kind"]=="dependency"}
