"""LI_011: Z-score normalize a list of numeric values (population std).

Contract:
- Inputs: values (list[int | float])
- Output: list[float] rounded to 6 decimal places using population std.
  Empty input returns []. All-equal input (std == 0) returns [0.0] * len(values).
"""
import math


def zscore_normalize(values):
    if not values:
        return []
    result = []
    for x in values:
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / len(values)
        std = math.sqrt(var)
        if std == 0.0:
            result.append(0.0)
        else:
            result.append(round((x - mean) / std, 6))
    return result
