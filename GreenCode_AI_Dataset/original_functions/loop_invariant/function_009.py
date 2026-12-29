# Accept sensor values under a configured limit and report rejects.
def accept_readings(values, config, on_reject):
    """Return values within the scaled limit; report the others to on_reject.

    on_reject must not modify config.
    """
    accepted = []
    for value in values:
        limit = config["limits"]["max"] * config["scale"]
        if value <= limit:
            accepted.append(value)
        else:
            on_reject(value)
    return accepted
