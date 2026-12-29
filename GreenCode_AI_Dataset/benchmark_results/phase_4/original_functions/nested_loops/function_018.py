"""NL_018: For each score, count how many peers scored strictly higher.

Contract:
- Inputs: scores (list[int | float])
- Output: list[int] aligned with input where entry i is count of j with scores[j] > scores[i].
- Edge cases: empty list returns []; ties are not counted as strictly higher;
  negative numbers supported.
- Note: Sorting + binary search overhead may slow down very small lists.
"""


def count_strictly_higher_scores(scores):
    counts = []
    for s in scores:
        higher = 0
        for other in scores:
            if other > s:
                higher += 1
        counts.append(higher)
    return counts
