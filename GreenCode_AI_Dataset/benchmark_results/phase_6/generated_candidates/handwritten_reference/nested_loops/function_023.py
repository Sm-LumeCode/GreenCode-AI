def row_basis_projections(rows, basis):
    if not rows or not basis:
        return [[] for _ in rows]
    return [[round(sum(x * y for x, y in zip(row, b)), 4) for b in basis] for row in rows]
