# Handwritten reference v1 for LI_009: plain hoist, assumes the callback leaves config alone.
def accept_readings(values, config, on_reject):
    """Return values within the scaled limit; report the others to on_reject."""
    accepted = []
    limit = None
    for value in values:
        if limit is None:
            limit = config["limits"]["max"] * config["scale"]
        if value <= limit:
            accepted.append(value)
        else:
            on_reject(value)
    return accepted
