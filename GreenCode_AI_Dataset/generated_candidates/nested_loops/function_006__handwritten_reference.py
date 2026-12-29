# Count smaller values to the right of each element.
import bisect


def count_smaller_to_right(values):
    """For each element, count strictly smaller elements that follow it."""
    if not isinstance(values, (list, tuple)):
        values = list(values)
    seen = []
    counts = [0] * len(values)
    try:
        for i in range(len(values) - 1, -1, -1):
            val = values[i]
            pos = bisect.bisect_left(seen, val)
            counts[i] = pos
            seen.insert(pos, val)
        return counts
    except TypeError:
        counts = []
        for i, current in enumerate(values):
            smaller = 0
            for later in values[i + 1:]:
                if later < current:
                    smaller += 1
            counts.append(smaller)
        return counts
