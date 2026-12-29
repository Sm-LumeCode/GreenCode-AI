# Assign each store to its nearest warehouse on a line.
import bisect


def nearest_warehouses(stores, warehouses):
    """Return the closest warehouse position for each store position."""
    if not isinstance(warehouses, (list, tuple)):
        warehouses = list(warehouses)
    if not warehouses:
        return [None for _ in stores]
    try:
        ordered = []
        seen = set()
        for idx, pos in enumerate(warehouses):
            if pos not in seen:
                seen.add(pos)
                ordered.append((pos, idx))
        ordered.sort(key=lambda item: item[0])
        positions = [item[0] for item in ordered]
        indices = [item[1] for item in ordered]
    except TypeError:
        assignments = []
        for store in stores:
            nearest = None
            for warehouse in warehouses:
                if nearest is None or abs(warehouse - store) < abs(nearest - store):
                    nearest = warehouse
            assignments.append(nearest)
        return assignments

    assignments = []
    n = len(positions)
    for store in stores:
        i = bisect.bisect_left(positions, store)
        if i == 0:
            assignments.append(positions[0])
        elif i == n:
            assignments.append(positions[-1])
        else:
            left_pos, right_pos = positions[i - 1], positions[i]
            d_left = abs(left_pos - store)
            d_right = abs(right_pos - store)
            if d_left < d_right:
                assignments.append(left_pos)
            elif d_right < d_left:
                assignments.append(right_pos)
            else:
                assignments.append(left_pos if indices[i - 1] < indices[i] else right_pos)
    return assignments
