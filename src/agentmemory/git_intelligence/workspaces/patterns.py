"""Match slash-separated workspace globs against known manifest directories only."""
import fnmatch
from functools import lru_cache

from ..reader import safe


def patterns(values):
    if not isinstance(values, list) or len(values) > 64:
        raise ValueError
    result = []
    for raw in values:
        if not safe(raw) or any(c in raw for c in "{}()\\:") or raw.count("[") != raw.count("]"):
            raise ValueError
        pattern = raw.removeprefix("!").removeprefix("./").rstrip("/")
        if (not pattern or pattern.startswith("/") or ".." in pattern.split("/")
                or len(pattern.split("/")) > 32):
            raise ValueError
        result.append(("!" if raw.startswith("!") else "") + pattern)
    return result


def matches(path, pattern):
    parts, glob = path.split("/"), pattern.split("/")

    @lru_cache(None)
    def visit(i, j):
        if j == len(glob):
            return i == len(parts)
        if glob[j] == "**":
            return visit(i, j + 1) or (i < len(parts) and visit(i + 1, j))
        return i < len(parts) and fnmatch.fnmatchcase(parts[i], glob[j]) and visit(i + 1, j + 1)
    return visit(0, 0)


def included(path, rules):
    return (any(matches(path, p) for p in rules if not p.startswith("!"))
            and not any(matches(path, p[1:]) for p in rules if p.startswith("!")))
