"""LI_024: Scale vector entries by 1 / len(items) when non-empty.

Contract:
- Inputs: items (list[float])
- Output: list[float] rounded to 6 places; [] returns [].
- Note: len(items) is O(1) in Python, so hoisting it is a tiny constant factor.
"""


def scale_by_length(items):
    out = []
    for x in items:
        out.append(round(x / len(items), 6))
    return out
