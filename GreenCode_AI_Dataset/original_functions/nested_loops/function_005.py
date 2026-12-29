# Find the two most distant points.
def farthest_pair(points):
    """Return the pair of points with the largest squared distance, or None."""
    best_pair = None
    best_distance = -1
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            dx = points[i][0] - points[j][0]
            dy = points[i][1] - points[j][1]
            if dx * dx + dy * dy > best_distance:
                best_distance = dx * dx + dy * dy
                best_pair = (points[i], points[j])
    return best_pair
