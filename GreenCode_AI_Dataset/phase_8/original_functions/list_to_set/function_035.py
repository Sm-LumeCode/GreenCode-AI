def function_035(alerts):
    """Count distinct alert signatures per sensor group in first-seen group order."""
    seen = {}
    for alert in alerts:
        sensor = alert["sensor"]
        if sensor not in seen:
            seen[sensor] = set()
        seen[sensor].add((alert["region"], alert["day"]))
    return {sensor: len(signatures) for sensor, signatures in seen.items()}
