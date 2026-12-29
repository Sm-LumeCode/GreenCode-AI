import math


def zscore_normalize(values):
    if not values:
        return []
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / n
    std = math.sqrt(var)
    if std == 0.0:
        return [0.0] * n
    return [round((x - mean) / std, 6) for x in values]
