def function_035(waves):
    """Find ordered pairs of deployment waves with conflicting service sets."""
    out = []
    for i, wave_i in enumerate(waves):
        set_i = set(wave_i)
        for j in range(i + 1, len(waves)):
            if set_i & set(waves[j]):
                out.append((i, j))
    return out