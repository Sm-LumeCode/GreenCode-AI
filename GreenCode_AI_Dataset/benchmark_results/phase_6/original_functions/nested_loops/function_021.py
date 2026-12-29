"""NL_021: Find the first index pair (i < j) whose values sum below a threshold.

Contract:
- Inputs: values (list[int | float]), limit (int | float)
- Output: tuple[int, int] | None (first lexicographic (i, j) with values[i]+values[j] < limit).
- Note: Early exit when small elements appear near the start.
"""


def first_pair_below_limit(values, limit):
    n = len(values)
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] + values[j] < limit:
                return (i, j)
    return None
