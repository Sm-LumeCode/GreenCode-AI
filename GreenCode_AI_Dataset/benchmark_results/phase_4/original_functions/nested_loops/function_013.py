"""NL_013: Count pairs of strings that share the exact same unique character set.

Contract:
- Inputs: strings (list[str])
- Output: int count of index pairs (i, j) with i < j such that set(strings[i]) == set(strings[j]).
- Edge cases: empty list or single string returns 0; duplicate strings match;
  case-sensitive.
"""


def count_same_charset_pairs(strings):
    count = 0
    n = len(strings)
    for i in range(n):
        chars_i = set(strings[i])
        for j in range(i + 1, n):
            if chars_i == set(strings[j]):
                count += 1
    return count
