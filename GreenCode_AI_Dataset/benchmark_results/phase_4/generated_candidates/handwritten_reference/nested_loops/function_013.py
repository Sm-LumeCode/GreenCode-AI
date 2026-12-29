def count_same_charset_pairs(strings):
    groups = {}
    for s in strings:
        sig = frozenset(s)
        groups[sig] = groups.get(sig, 0) + 1
    return sum(c * (c - 1) // 2 for c in groups.values())
