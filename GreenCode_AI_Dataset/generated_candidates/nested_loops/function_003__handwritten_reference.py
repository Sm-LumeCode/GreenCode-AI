# Detect overlapping room bookings.
def overlapping_bookings(bookings):
    """Return (label_a, label_b) for every overlapping pair of (label, start, end)."""
    indexed = sorted(enumerate(bookings), key=lambda item: (item[1][1], item[0]))
    active = []
    pairs = []
    for idx_b, (label_b, start_b, end_b) in indexed:
        next_active = []
        for idx_a, label_a, start_a, end_a in active:
            if end_a > start_b:
                next_active.append((idx_a, label_a, start_a, end_a))
                if start_a < end_b:
                    if idx_a < idx_b:
                        pairs.append((idx_a, idx_b, label_a, label_b))
                    else:
                        pairs.append((idx_b, idx_a, label_b, label_a))
        active = next_active
        active.append((idx_b, label_b, start_b, end_b))
    pairs.sort(key=lambda item: (item[0], item[1]))
    return [(label_a, label_b) for _, _, label_a, label_b in pairs]
