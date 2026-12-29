# Find the first login event coming from a flagged IP address.
def first_flagged_login(events, flagged_ips):
    """Return the first event whose "ip" is flagged, else None."""
    flagged_ips_set = set(flagged_ips)
    for event in events:
        if event["ip"] in flagged_ips_set:
            return event
    return None
