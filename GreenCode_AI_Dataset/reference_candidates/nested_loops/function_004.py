# Multiply two dense matrices.
def matrix_multiply(a, b):
    """Return the matrix product a x b for rectangular lists of lists."""
    if not a or not b:
        return []
    if len(a[0]) != len(b):
        raise ValueError("incompatible shapes")
    b_cols = [list(col) for col in zip(*b)]
    return [
        [sum(x * y for x, y in zip(row, col)) for col in b_cols]
        for row in a
    ]
