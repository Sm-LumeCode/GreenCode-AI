"""NL_028: Find the first pair of intervals that have identical (start, end).

Contract:
- Inputs: intervals (list[tuple[int, int]])
- Output: tuple[int, int] | None (first duplicate interval left-to-right).
"""


def first_identical_interval(intervals):
    n = len(intervals)
    for j in range(n):
        cur = intervals[j]
        for i in range(j):
            if intervals[i] == cur:
                return cur
    return None
