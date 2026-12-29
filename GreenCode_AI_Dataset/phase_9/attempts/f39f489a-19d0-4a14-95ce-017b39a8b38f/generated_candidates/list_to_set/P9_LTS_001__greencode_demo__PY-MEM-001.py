def select_maintenance_slots(requests, approved_slots):
    """Return requested maintenance slots approved for dispatch."""
    selected = []
    approved_slots_set = set(approved_slots)
    for request in requests:
        slot = request["slot"]
        if slot in approved_slots_set:
            selected.append(request)
    return selected
