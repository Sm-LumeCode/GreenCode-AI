def sum_manhattan_distances(points):
    if len(points) < 2:
        return 0

    def _axis_sum(coords):
        coords.sort()
        total = 0
        prefix = 0
        for i, val in enumerate(coords):
            total += val * i - prefix
            prefix += val
        return total

    return _axis_sum([p[0] for p in points]) + _axis_sum([p[1] for p in points])
