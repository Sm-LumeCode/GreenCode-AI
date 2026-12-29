def function_033(observations, calibrations):
    """Match sensor calibration records to the first same-device version."""
    out = []
    for obs in observations:
        found = None
        for i, cal in enumerate(calibrations):
            if cal["device"] == obs["device"] and cal["version"] == obs["version"]:
                found = i
                break
        out.append(found)
    return out
