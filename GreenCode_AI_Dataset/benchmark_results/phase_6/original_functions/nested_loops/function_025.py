"""NL_025: Check if any pair of 2D points is strictly closer than min_dist.

Contract:
- Inputs: points (list[tuple[float, float]]), min_dist (float)
- Output: bool (True if Euclidean distance < min_dist for some i < j).
- Note: Grid/sorting setup cost can outweigh brute force on small point sets.
"""


def has_close_point_pair(points, min_dist):
    thresh_sq = min_dist * min_dist
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        for j in range(i + 1, n):
            dx = x1 - points[j][0]
            dy = y1 - points[j][1]
            if dx * dx + dy * dy < thresh_sq:
                return True
    return False
