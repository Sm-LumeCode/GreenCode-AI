def function_032(shipments, windows):
    """Pair shipment records with all compatible loading-bay windows."""
    # Build a mapping from bay to list of window indices preserving order
    bay_to_indices = {}
    for idx, w in enumerate(windows):
        bay_to_indices.setdefault(w["bay"], []).append(idx)

    out = []
    for s in shipments:
        matches = []
        # Only iterate windows that share the same bay
        for idx in bay_to_indices.get(s["bay"], []):
            w = windows[idx]
            if s["start"] < w["end"] and w["start"] < s["end"]:
                matches.append(idx)
        out.append(matches)
    return out