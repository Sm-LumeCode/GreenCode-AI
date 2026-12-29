def merge_maintenance_windows(windows):
    """Merge overlapping or touching maintenance windows.

    Parameters
    ----------
    windows : list[tuple[int, int]]
        List of (start, end) tuples where ``start <= end``.

    Returns
    -------
    list[tuple[int, int]]
        Sorted list of disjoint merged windows. Windows that touch
        (``a_end == b_start``) are merged.

    Notes
    -----
    * The input list is not mutated.
    * Empty input returns an empty list.
    """
    if not windows:
        return []

    # Sort by start time; this guarantees that any overlapping or touching
    # windows will appear consecutively.
    sorted_windows = sorted(windows, key=lambda w: w[0])

    merged = []
    cur_start, cur_end = sorted_windows[0]
    for start, end in sorted_windows[1:]:
        # If the current window overlaps or touches the previous one, extend
        # the current interval.
        if start <= cur_end:  # touching or overlapping
            cur_end = max(cur_end, end)
        else:
            # No overlap – push the finished interval and start a new one.
            merged.append((cur_start, cur_end))
            cur_start, cur_end = start, end
    # Append the last interval.
    merged.append((cur_start, cur_end))
    return merged
