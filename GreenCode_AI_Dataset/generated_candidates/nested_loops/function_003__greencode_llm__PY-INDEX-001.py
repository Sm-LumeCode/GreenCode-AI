def overlapping_bookings(bookings):
    """Return (label_a, label_b) for every overlapping pair of (label, start, end)."""
    # Sort bookings by start time to enable sweep line algorithm
    sorted_bookings = sorted(bookings, key=lambda x: x[1])
    clashes = []
    # Maintain a list of active bookings whose end time is greater than current start
    active = []
    for label_b, start_b, end_b in sorted_bookings:
        # Remove bookings that have ended before the current start
        active = [(la, ea) for la, ea in active if ea > start_b]
        # Any remaining active booking overlaps with the current one
        for label_a, end_a in active:
            clashes.append((label_a, label_b))
        # Add current booking to active list
        active.append((label_b, end_b))
    return clashes