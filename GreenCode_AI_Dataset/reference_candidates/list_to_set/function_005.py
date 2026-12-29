# Find the first login event coming from a flagged IP address.
def first_flagged_login(events, flagged_ips):
    """Return the first event whose "ip" is flagged, else None."""
    if isinstance(flagged_ips, str):
        flagged = flagged_ips
    else:
        try:
            flagged = set(flagged_ips)
        except TypeError:
            flagged = flagged_ips
    for event in events:
        if event["ip"] in flagged:
            return event
    return None
