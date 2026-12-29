def function_035(waves):
    """Find ordered pairs of deployment waves with conflicting service sets."""
    out = []
    for i in range(len(waves)):
        for j in range(i + 1, len(waves)):
            if any(service in waves[j] for service in waves[i]):
                out.append((i, j))
    return out
