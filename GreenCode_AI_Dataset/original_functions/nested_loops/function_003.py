# Detect overlapping room bookings.
def overlapping_bookings(bookings):
    """Return (label_a, label_b) for every overlapping pair of (label, start, end)."""
    clashes = []
    for i, (label_a, start_a, end_a) in enumerate(bookings):
        for label_b, start_b, end_b in bookings[i + 1:]:
            if start_a < end_b and start_b < end_a:
                clashes.append((label_a, label_b))
    return clashes
