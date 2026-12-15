"""Ephemeral comparison of tracked regular files with the committed tree."""

import hashlib
import os
import stat

from .reader import MAX_FILE, MAX_TOTAL, Reader, ScanError, decode
from .scan import context
from .source import analyze


def local_changes(memory, config):
    checkout, _, _ = context(memory)
    if not checkout:
        raise ScanError("No commit to compare.")
    reader = Reader(checkout.root)
    tracked = {decode(p) for p in reader.git("ls-files", "-z", "--cached").split(b"\0")}
    tree = reader.tree(checkout.commit, config["prefix"], config["quick"])
    changed = []
    remaining = MAX_TOTAL
    for path, oid in tree.items():
        reader.check()
        if config["exclude"] and path.startswith(config["exclude"] + "/"):
            continue
        if path not in tracked:
            changed.append(dict(path=path, change="Removed from index"))
            continue
        target = checkout.root / path
        try:
            if target.resolve(strict=True) != target or not target.is_relative_to(checkout.root):
                raise ValueError
            before = target.lstat()
            if (
                not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or before.st_size > min(remaining, MAX_FILE)
            ):
                raise ValueError
            flags = (
                os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0)
                | getattr(os, "O_BINARY", 0)
            )
            with os.fdopen(os.open(target, flags), "rb") as stream:
                if not os.path.samestat(os.fstat(stream.fileno()), before):
                    raise ValueError
                data = stream.read(before.st_size + 1)
                if len(data) != before.st_size or target.resolve(strict=True) != target:
                    raise ValueError
            remaining -= len(data)
            actual = hashlib.new(
                "sha1" if len(oid) == 40 else "sha256", f"blob {len(data)}\0".encode() + data
            ).hexdigest()
            if actual != oid:
                changed.append(dict(path=path, change="Uncommitted", **analyze(path, data)))
        except FileNotFoundError:
            changed.append(dict(path=path, change="Missing"))
        except (OSError, RuntimeError, ValueError):
            reader.gaps.add("Unsafe or oversized local path")
    if context(memory)[0] != checkout:
        raise ScanError("Worktree changed.")
    return dict(state="Uncommitted", head=checkout.commit, items=changed, gaps=sorted(reader.gaps))
