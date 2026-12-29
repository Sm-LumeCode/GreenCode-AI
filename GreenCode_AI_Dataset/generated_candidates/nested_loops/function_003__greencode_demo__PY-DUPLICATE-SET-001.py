# Detect overlapping room bookings.
def overlapping_bookings(bookings):
    """Return (label_a, label_b) for every overlapping pair of (label, start, end)."""
    clashes = []
    seen = set()
    seen_duplicates = set()
    for i, value in enumerate(bookings):
        if value in seen and value not in seen_duplicates:
            duplicates.append(value)
            seen_duplicates.add(value)
        seen.add(value)
    return clashes
