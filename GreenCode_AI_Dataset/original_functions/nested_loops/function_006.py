# Count smaller values to the right of each element.
def count_smaller_to_right(values):
    """For each element, count strictly smaller elements that follow it."""
    counts = []
    for i, current in enumerate(values):
        smaller = 0
        for later in values[i + 1:]:
            if later < current:
                smaller += 1
        counts.append(smaller)
    return counts
