# Find the first login event coming from a flagged IP address.
def first_flagged_login(events, flagged_ips):
    """Return the first event whose "ip" is flagged, else None."""
    for event in events:
        if event["ip"] in flagged_ips:
            return event
    return None
