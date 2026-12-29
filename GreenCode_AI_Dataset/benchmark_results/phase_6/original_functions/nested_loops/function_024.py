"""NL_024: Find the minimum value in each contiguous block of fixed size k.

Contract:
- Inputs: values (list[int | float]), block_size (int)
- Output: list of block minimums. block_size <= 0 raises ValueError.
"""


def block_minimums(values, block_size):
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    mins = []
    for start in range(0, len(values), block_size):
        best = values[start]
        for idx in range(start + 1, min(start + block_size, len(values))):
            if values[idx] < best:
                best = values[idx]
        mins.append(best)
    return mins
