"""NL_030: Compute pairwise Manhattan distance sum for a list of 2D grid points.

Contract:
- Inputs: points (list[tuple[int, int]])
- Output: int sum of |x_i - x_j| + |y_i - y_j| over all i < j.
- Note: Sorting-based 1D prefix sum has setup overhead on small point counts.
"""


def sum_manhattan_distances(points):
    total = 0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        for j in range(i + 1, n):
            x2, y2 = points[j]
            total += abs(x1 - x2) + abs(y1 - y2)
    return total
