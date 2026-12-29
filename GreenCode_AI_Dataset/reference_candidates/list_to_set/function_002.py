# Remove repeated items while keeping first-seen order.
def dedupe_preserve_order(items):
    """Return items without duplicates, in first-seen order. Items should be hashable."""
    seen = set()
    result = []
    unhashable = []
    for item in items:
        try:
            if item not in seen:
                seen.add(item)
                result.append(item)
        except TypeError:
            if item not in unhashable and item not in result:
                unhashable.append(item)
                result.append(item)
    return result
