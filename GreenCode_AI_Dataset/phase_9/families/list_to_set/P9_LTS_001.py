def select_maintenance_slots(requests, approved_slots):
    """Return requested maintenance slots approved for dispatch."""
    selected = []
    for request in requests:
        slot = request["slot"]
        if slot in approved_slots:
            selected.append(request)
    return selected
