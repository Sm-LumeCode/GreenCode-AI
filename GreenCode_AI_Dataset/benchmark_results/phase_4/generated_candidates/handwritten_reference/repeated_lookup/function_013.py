def device_reading_bounds(readings):
    bounds = {}
    for device, val in readings:
        if device in bounds:
            lo, hi = bounds[device]
            if val < lo:
                lo = val
            if val > hi:
                hi = val
            bounds[device] = (lo, hi)
        else:
            bounds[device] = (val, val)
    return bounds
