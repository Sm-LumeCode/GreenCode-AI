def pair_route_windows(trips, windows):
    """Return trip/window pairs sharing an exact route key."""
    pairs = []
    for trip in trips:
        for window in windows:
            if trip["route_key"] == window["route_key"]:
                pairs.append((trip, window))
    return pairs
