"""NL_014: Count elements strictly greater than threshold in each trailing window.

Contract (explicit clarification):
- Inputs: values (list[int | float]), window_size (int), threshold (int | float)
- Window boundaries: for each index i in 0..len(values)-1, the inclusive
  trailing window is values[max(0, i - window_size + 1) : i + 1].
- Threshold comparison: strictly greater than (x > threshold). Equal values
  are NOT counted.
- Output: list[int] of length len(values), one count per index.
- Edge cases: window_size <= 0 raises ValueError; empty values returns [];
  values equal to threshold are excluded; negative numbers supported.
"""


def count_window_above_threshold(values, window_size, threshold):
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    counts = []
    for i in range(len(values)):
        start = max(0, i - window_size + 1)
        hits = 0
        for j in range(start, i + 1):
            if values[j] > threshold:
                hits += 1
        counts.append(hits)
    return counts
