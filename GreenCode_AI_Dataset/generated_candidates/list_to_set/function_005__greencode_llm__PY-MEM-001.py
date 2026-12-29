def first_flagged_login(events, flagged_ips):
    """Return the first event whose "ip" is flagged, else None."""
    flagged_set = set(flagged_ips)
    for event in events:
        if event["ip"] in flagged_set:
            return event
    return None