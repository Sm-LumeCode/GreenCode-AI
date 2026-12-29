def pair_route_windows(trips, windows):
    """Return trip/window pairs sharing an exact route key."""
    # Runtime fallback preserves behavior for inputs outside the v10 profile.
    if type(trips) not in (list, tuple) or type(windows) not in (list, tuple):
        pairs = []
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    pairs = []
    if not trips or not windows:
        return pairs
    if any(type(item) is not dict for item in trips) or any(type(item) is not dict for item in windows):
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    # The first trip key is read before any window key, matching source order.
    first_key = trips[0]["route_key"]
    if type(first_key) is not str:
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    index = {}
    for window in windows:
        key = window["route_key"]
        if type(key) is not str:
            for trip in trips:
                for original_window in windows:
                    if trip["route_key"] == original_window["route_key"]:
                        pairs.append((trip, original_window))
            return pairs
        index.setdefault(key, []).append(window)
    for trip in trips:
        key = trip["route_key"]
        if type(key) is not str:
            pairs = []
            for original_trip in trips:
                for window in windows:
                    if original_trip["route_key"] == window["route_key"]:
                        pairs.append((original_trip, window))
            return pairs
        for window in index.get(key, ()):
            pairs.append((trip, window))
    return pairs
