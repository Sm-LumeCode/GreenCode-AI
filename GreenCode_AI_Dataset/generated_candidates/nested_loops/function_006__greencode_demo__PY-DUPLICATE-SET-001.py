# Count smaller values to the right of each element.
def count_smaller_to_right(values):
    """For each element, count strictly smaller elements that follow it."""
    counts = []
    seen = set()
    seen_duplicates = set()
    for i, current in enumerate(values):
        if current in seen and current not in seen_duplicates:
            duplicates.append(current)
            seen_duplicates.add(current)
        seen.add(current)
    return counts
