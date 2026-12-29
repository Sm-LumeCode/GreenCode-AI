def matrix_multiply(a, b):
    """Return the matrix product a x b for rectangular lists of lists."""
    if not a or not b:
        return []
    if len(a[0]) != len(b):
        raise ValueError("incompatible shapes")
    rows_a, cols_a = len(a), len(a[0])
    rows_b, cols_b = len(b), len(b[0])
    result = [[0] * cols_b for _ in range(rows_a)]
    for i in range(rows_a):
        ai = a[i]
        for j in range(cols_b):
            s = 0
            for k in range(cols_a):
                s += ai[k] * b[k][j]
            result[i][j] = s
    return result