"""NL_023: Compute row-wise dot products of small vectors against a tiny basis.

Contract:
- Inputs: rows (list[list[int | float]]), basis (list[list[int | float]])
- Output: list[list[float]] of dot products rounded to 4 decimal places.
"""


def row_basis_projections(rows, basis):
    out = []
    for row in rows:
        proj = []
        for b in basis:
            total = 0.0
            for x, y in zip(row, b):
                total += x * y
            proj.append(round(total, 4))
        out.append(proj)
    return out
