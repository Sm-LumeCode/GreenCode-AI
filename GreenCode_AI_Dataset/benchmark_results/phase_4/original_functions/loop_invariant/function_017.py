"""LI_017: Normalize and apply a weight vector to a batch of numeric rows.

Contract:
- Inputs: rows (list[list[int | float]]), weights (list[int | float])
- Output: list[float] rounded to 6 places, where each row yields
  sum(v * (w / sum(weights)) for v, w in zip(row, weights)).
- Edge cases: empty rows returns [] even if sum(weights) == 0; non-empty rows
  with sum(weights) == 0 raises ZeroDivisionError.
"""


def weighted_row_scores(rows, weights):
    scores = []
    for row in rows:
        total = 0.0
        for v, w in zip(row, weights):
            total += v * (w / sum(weights))
        scores.append(round(total, 6))
    return scores
