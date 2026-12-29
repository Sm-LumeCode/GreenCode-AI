"""RL_013: Group sensor readings by device and return (min, max) per device.

Contract:
- Inputs: readings (list[tuple[str, int | float]] as (device_id, value))
- Output: dict[str, tuple[int | float, int | float]] in first-seen device order.
- Edge cases: empty readings returns {}; single reading per device; negatives.
"""


def device_reading_bounds(readings):
    bounds = {}
    for device, _ in readings:
        if device not in bounds:
            vals = [v for d, v in readings if d == device]
            bounds[device] = (min(vals), max(vals))
    return bounds
