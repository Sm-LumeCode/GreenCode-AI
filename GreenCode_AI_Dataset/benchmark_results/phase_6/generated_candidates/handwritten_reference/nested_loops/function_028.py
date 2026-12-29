def first_identical_interval(intervals):
    seen = set()
    for cur in intervals:
        if cur in seen:
            return cur
        seen.add(cur)
    return None
