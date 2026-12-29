# Find the two most distant points.
def farthest_pair(points):
    """Return the pair of points with the largest squared distance, or None."""
    n = len(points)
    if n < 2:
        return None
    best_pair = None
    best_distance = -1
    for i in range(n):
        xi, yi = points[i][0], points[i][1]
        for j in range(i + 1, n):
            dx = xi - points[j][0]
            dy = yi - points[j][1]
            d = dx * dx + dy * dy
            if d > best_distance:
                best_distance = d
                best_pair = (points[i], points[j])
    return best_pair
