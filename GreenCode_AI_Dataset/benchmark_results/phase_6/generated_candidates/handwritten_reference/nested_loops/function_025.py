def has_close_point_pair(points, min_dist):
    if len(points) < 2 or min_dist <= 0:
        return False
    thresh_sq = min_dist * min_dist
    ordered = sorted(points, key=lambda p: p[0])
    n = len(ordered)
    for i in range(n):
        x1, y1 = ordered[i]
        for j in range(i + 1, n):
            dx = ordered[j][0] - x1
            if dx * dx >= thresh_sq:
                break
            dy = y1 - ordered[j][1]
            if dx * dx + dy * dy < thresh_sq:
                return True
    return False
