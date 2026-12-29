"""NL_026: Count inversions (i < j and values[i] > values[j]) in a numeric list.

Contract:
- Inputs: values (list[int | float])
- Output: int count of inverted pairs.
- Note: Merge-sort overhead can make small arrays slower than direct loops.
"""


def count_array_inversions(values):
    inv = 0
    n = len(values)
    for i in range(n):
        vi = values[i]
        for j in range(i + 1, n):
            if vi > values[j]:
                inv += 1
    return inv
