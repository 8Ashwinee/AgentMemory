"""Extract structural evidence from NUL-delimited Git records."""

import re
from collections import Counter
from itertools import combinations
from pathlib import PurePosixPath

from .reader import ScanError, allowed, decode, safe

MANIFESTS = {"pyproject.toml", "package.json"}


def window(reader, head, limit):
    data = reader.git("rev-list", "--topo-order", "--parents", "--timestamp", f"--max-count={limit}", head)
    return [
        (oid, parents, int(date))
        for date, oid, *parents in (line.split() for line in data.decode().splitlines())
    ]


def changes(tokens, reader, prefix, exclude):
    files = []
    pos = 0
    while pos < len(tokens) and tokens[pos].lstrip(b"\n").startswith(b":"):
        before, after, old, new, action = tokens[pos].strip().removeprefix(b":").split()
        pos += 1
        first = path = decode(tokens[pos])
        pos += 1
        if action.startswith(b"R"):
            path = decode(tokens[pos])
            pos += 1
        valid = all(
            allowed(p)
            and (not prefix or p.startswith(prefix + "/"))
            and not (exclude and p.startswith(exclude + "/"))
            for p in (path, first)
        )
        if not valid or any(m not in (b"000000", b"100644", b"100755") for m in (before, after)):
            reader.metrics["skipped_changes"] = reader.metrics.get("skipped_changes", 0) + 1
            reader.gaps.add("Excluded changes")
            continue
        files.append(
            dict(path=path, previous=first, action=action.decode(), old=old.decode(), new=new.decode(),
                 modes=before.decode()[-3:] + ":" + after.decode()[-3:])
        )
    stats = {}
    while pos < len(tokens) and tokens[pos]:
        added, removed, name = tokens[pos].split(b"\t", 2)
        pos += 1
        if not name:
            name = tokens[pos + 1]
            pos += 2
        stats[decode(name)] = (added, removed)
    for item in files:
        a, d = stats.get(item["path"], (b"-", b"-"))
        if a.isdigit() and d.isdigit():
            item.update(added=int(a), removed=int(d))
        else:
            item.update(binary=True)
    return files


def read_batch(reader, commits, prefix, exclude):
    raw = reader.git(
        "log",
        "--no-walk=unsorted",
        "--stdin",
        "--raw",
        "--numstat",
        "-z",
        "--no-abbrev",
        "--no-ext-diff",
        "--no-textconv",
        "--no-notes",
        "--no-color",
        "--no-show-signature",
        "--find-renames=100%",
        "--format=%x00%H%x00%s%x00%b",
        stdin="".join(oid + "\n" for oid in commits).encode(),
    )
    tokens = raw.split(b"\0")
    markers = [
        i
        for i in range(1, len(tokens))
        if tokens[i] and not tokens[i - 1] and tokens[i].decode("ascii", "ignore") in commits
    ]
    if len(markers) != len(commits):
        raise ScanError("Incomplete Git history.")
    for i, stop in zip(markers, markers[1:] + [len(tokens)], strict=True):
        oid = tokens[i].decode()
        subject = safe(decode(tokens[i + 1])) or "Subject withheld"
        body = decode(tokens[i + 2][:4096])
        target = re.search(r"(?im)^This reverts commit ([a-f0-9]{40,64})\.?", body)
        reason = re.search(r"(?im)^Reason: (.+)$", body)
        skipped = reader.metrics.get("skipped_changes", 0)
        files = changes(tokens[i + 3 : stop], reader, prefix, exclude)
        if len(files) > 500:
            reader.gaps.add("Large change truncated")
        yield (
            oid,
            dict(
                excluded=skipped != reader.metrics.get("skipped_changes", 0),
                subject=subject,
                target=target[1] if target else None,
                reason=safe(reason[1]) if reason else "",
                total=len(files),
                changes=files[:500],
            ),
        )


def timeline(records, manifests, tree, emit, gaps, shallow):
    frequency = Counter()
    counts = Counter()
    churn = Counter()
    latest = {}
    pairs = Counter()
    excluded = 0
    comparisons = 0
    for oid, entry in records.items():
        files = entry["changes"]
        if entry["total"] > len(files):
            gaps.add("Large change truncated")
        if len(entry["parents"]) > 1:
            emit("merge", "", "Merge", oid, parents=entry["parents"], date=entry["date"])
            continue
        if not files:
            continue
        paths = sorted({f["path"] for f in files if not f.get("binary")})
        kind = "change"
        subject = entry["subject"]
        match = re.match(r"^(\w+)(?:\([^)]*\))?!?:", subject)
        if match:
            kind = (
                match[1]
                if match[1] in {"fix", "feat", "docs", "refactor", "test", "chore", "perf", "build", "ci"}
                else "change"
            )
        if "migration" in " ".join(paths).lower():
            kind = "migration" if kind == "change" else kind
        info = dict(
            date=entry["date"],
            parents=entry["parents"],
            subject=subject,
            tests_changed=any("test" in p.lower() for p in paths),
        )
        if entry["target"] or subject.lower().startswith("revert"):
            kind = "revert"
            source = records.get(entry["target"])
            reverse = {(f["path"], f["previous"], f["new"], f["old"]) for f in files}
            inverse = bool(
                source
                and source["changes"]
                and source["total"] == len(files) == entry["total"]
                and reverse == {(f["previous"], f["path"], f["old"], f["new"]) for f in source["changes"]}
            )
            info.update(
                target=entry["target"],
                inverse_in_scope=inverse,
                reason="Author statement — " + entry["reason"] if entry["reason"] else "Reason unknown",
            )
        if entry["total"] > 50 or comparisons + len(paths) ** 2 > 500000:
            if entry["total"] <= 50:
                gaps.add("Pair comparison limit")
            excluded += 1
        else:
            comparisons += len(paths) ** 2
            counts.update(paths)
            pairs.update(combinations(paths, 2))
        for f in files:
            path = f["path"]
            if not f.get("binary"):
                latest.setdefault(path, entry["date"])
                frequency[path] += 1
                churn[path] += f["added"] + f["removed"]
            emit(
                kind,
                path,
                "Change with tests" if kind == "fix" and info["tests_changed"] else "Commit",
                oid,
                **info,
                **{k: v for k, v in f.items() if k not in ("path", "modes")},
            )
            if (
                PurePosixPath(path).name not in MANIFESTS
                or path != f["previous"]
                or (shallow and not entry["parents"])
            ):
                continue

            def deps(key, path=path):
                return set() if not key.strip("0") else manifests.get((path, key))

            before, after = deps(f["old"]), deps(f["new"])
            if before is None or after is None:
                gaps.add("Incomplete dependency history")
                continue
            current = manifests.get((path, tree.get(path)))
            for dep in sorted(before ^ after):
                emit(
                    "dependency",
                    path,
                    ("Added " if dep in after else "Removed ") + dep,
                    oid,
                    date=entry["date"],
                    old=f["old"],
                    new=f["new"],
                    dependency=dep,
                    in_head_manifest=None if current is None else dep in current,
                )
    for path, count in frequency.items():
        emit("activity", path, "File activity", commits=count, lines=churn[path], last=latest[path])
    for (a, b), n in pairs.items():
        if n >= 3:
            union = counts[a] + counts[b] - n
            emit(
                "pair",
                a,
                "Changed together",
                other=b,
                shared=n,
                union=union,
                jaccard=round(n / union, 3),
                basis="inferred",
            )
    from .reversals import candidates
    for oid, path, target in candidates(records):
        emit("inverse", path, "Possible reversal", oid, basis="inferred", target=target,
             date=records[oid]["date"], reason="Reason unknown")
    return excluded
