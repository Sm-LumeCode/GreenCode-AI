def all_distinct_lengths(strings):
    seen = set()
    for s in strings:
        ln = len(s)
        if ln in seen:
            return False
        seen.add(ln)
    return True
