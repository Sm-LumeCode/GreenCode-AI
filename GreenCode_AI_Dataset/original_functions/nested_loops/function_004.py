# Multiply two dense matrices.
def matrix_multiply(a, b):
    """Return the matrix product a x b for rectangular lists of lists."""
    if not a or not b:
        return []
    if len(a[0]) != len(b):
        raise ValueError("incompatible shapes")
    result = [[0] * len(b[0]) for _ in range(len(a))]
    for i in range(len(a)):
        for j in range(len(b[0])):
            for k in range(len(b)):
                result[i][j] += a[i][k] * b[k][j]
    return result
