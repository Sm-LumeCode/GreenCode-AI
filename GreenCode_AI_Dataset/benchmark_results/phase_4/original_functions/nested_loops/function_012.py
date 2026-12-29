"""NL_012: Compute trailing sliding-window sum for each index.

Contract:
- Inputs: values (list[int | float]), window_size (int)
- Output: list of window sums aligned with input. For index i, sums
  values[max(0, i - window_size + 1) : i + 1].
- Edge cases: window_size <= 0 raises ValueError; empty values returns [];
  window_size == 1 returns copy of values.
- Note: For tiny window_size, rolling update may be neutral or slower.
"""


def sliding_window_sums(values, window_size):
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    result = []
    for i in range(len(values)):
        start = max(0, i - window_size + 1)
        total = 0
        for j in range(start, i + 1):
            total += values[j]
        result.append(total)
    return result
