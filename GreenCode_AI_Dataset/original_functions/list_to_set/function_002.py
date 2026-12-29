# Remove repeated items while keeping first-seen order.
def dedupe_preserve_order(items):
    """Return items without duplicates, in first-seen order. Items should be hashable."""
    seen = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return seen
