"""NL_029: Check whether a small list of strings has all pairwise distinct lengths.

Contract:
- Inputs: strings (list[str])
- Output: bool (True if no two strings have the same length).
"""


def all_distinct_lengths(strings):
    n = len(strings)
    for i in range(n):
        li = len(strings[i])
        for j in range(i + 1, n):
            if li == len(strings[j]):
                return False
    return True
