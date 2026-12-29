from bisect import bisect_left


def batch_longest_common_prefix(words, queries):
    if not queries:
        return {}
    if not words:
        result = {}
        for q in queries:
            if q not in result:
                result[q] = ""
        return result
    ordered = sorted(words)
    n = len(ordered)
    result = {}
    for q in queries:
        if q in result:
            continue
        start = bisect_left(ordered, q)
        if start >= n or not ordered[start].startswith(q):
            result[q] = ""
            continue
        prefix = ordered[start]
        idx = start + 1
        while idx < n and ordered[idx].startswith(q):
            w = ordered[idx]
            limit = min(len(prefix), len(w))
            k = 0
            while k < limit and prefix[k] == w[k]:
                k += 1
            prefix = prefix[:k]
            if not prefix:
                break
            idx += 1
        result[q] = prefix
    return result
