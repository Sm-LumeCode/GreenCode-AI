def function_035(alerts):
    """Return first-seen unique (region, day) alert keys."""
    out = []
    seen = set()
    for alert in alerts:
        key = (alert["region"], alert["day"])
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out