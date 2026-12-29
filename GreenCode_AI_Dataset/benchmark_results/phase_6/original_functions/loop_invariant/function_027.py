"""LI_027: Clamp values into [low, high] where bounds come from a bounds tuple.

Contract:
- Inputs: values (list[int | float]), bounds (tuple[int | float, int | float])
- Output: list[int | float] clamped values; [] returns [].
"""


def clamp_to_bounds(values, bounds):
    out = []
    for v in values:
        lo, hi = bounds[0], bounds[1]
        if v < lo:
            out.append(lo)
        elif v > hi:
            out.append(hi)
        else:
            out.append(v)
    return out
