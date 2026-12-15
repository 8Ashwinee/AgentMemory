"""Exact Dice matches via rare-token prefix indexing."""

from collections import Counter, defaultdict

from ..similarity import _words

MAX_CANDIDATES = 250_000


def similar_pairs(items):
    words = {item["id"]: _words(item["title"], item["body"]) for item in items}
    frequency = Counter(token for tokens in words.values() for token in tokens)
    postings = defaultdict(list)
    checked = count = 0
    examples = []
    for key, tokens in words.items():
        n = len(tokens)
        if n < 2:
            continue
        # Dice >= .7 requires intersection >= ceil(7*n/13) even for a subset.
        # The earliest shared token in a global ordering must be in both prefixes.
        required = max(2, (7 * n + 12) // 13)
        prefix = sorted(tokens, key=lambda t: (frequency[t], t))[:n - required + 1]
        seen = set()
        for token in prefix:
            for other in postings[token]:
                if other in seen:
                    continue
                seen.add(other)
                m = len(words[other])
                if 20 * min(n, m) < 7 * (n + m):
                    continue
                if checked >= MAX_CANDIDATES:
                    return count, examples, checked, False
                checked += 1
                common = len(tokens & words[other])
                if common >= 2 and 20 * common >= 7 * (n + m):
                    count += 1
                    if len(examples) < 50:
                        examples.append([other, key])
            postings[token].append(key)
    return count, examples, checked, True
