def count_smaller_to_right(values):
    """For each element, count strictly smaller elements that follow it."""
    from bisect import bisect_left
    counts = [0] * len(values)
    sorted_suffix = []
    for idx in range(len(values) - 1, -1, -1):
        val = values[idx]
        # Number of elements in sorted_suffix that are strictly smaller than val
        counts[idx] = bisect_left(sorted_suffix, val)
        # Insert val into sorted_suffix maintaining sorted order
        bisect.insort_left(sorted_suffix, val)
    return counts