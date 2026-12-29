def function_033(observations, calibrations):
    """Match sensor calibration records to the first same-device version."""
    # Build an index of calibrations by (device, version) using dict.setdefault
    index = {}
    for i, cal in enumerate(calibrations):
        key = (cal["device"], cal["version"])
        index.setdefault(key, i)
    out = []
    for obs in observations:
        key = (obs["device"], obs["version"])
        found = index.get(key)
        out.append(found)
    return out