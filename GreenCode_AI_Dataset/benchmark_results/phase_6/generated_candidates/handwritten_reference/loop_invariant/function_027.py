def clamp_to_bounds(values, bounds):
    if not values:
        return []
    lo, hi = bounds[0], bounds[1]
    out = []
    for v in values:
        if v < lo:
            out.append(lo)
        elif v > hi:
            out.append(hi)
        else:
            out.append(v)
    return out
