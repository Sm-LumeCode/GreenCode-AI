# Handwritten reference v2 for LI_009: cache the limit, discard it after any user code runs.
def accept_readings(values, config, on_reject):
    """Return values within the scaled limit; report the others to on_reject."""
    accepted = []
    cached = False
    for value in values:
        if not cached:
            limit = config["limits"]["max"] * config["scale"]
            cached = (type(values) is list and type(config) is dict
                      and type(config["limits"]) is dict
                      and type(config["limits"]["max"]) in (int, float)
                      and type(config["scale"]) in (int, float))
        if type(value) is not int and type(value) is not float:
            cached = False
        if value <= limit:
            accepted.append(value)
        else:
            on_reject(value)
            cached = False
    return accepted
