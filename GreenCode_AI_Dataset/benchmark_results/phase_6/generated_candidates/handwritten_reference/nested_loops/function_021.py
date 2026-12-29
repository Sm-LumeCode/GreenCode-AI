def first_pair_below_limit(values, limit):
    n = len(values)
    if n < 2:
        return None
    ordered = sorted((v, idx) for idx, v in enumerate(values))
    if ordered[0][0] + ordered[1][0] >= limit:
        return None
    for i in range(n):
        vi = values[i]
        for j in range(i + 1, n):
            if vi + values[j] < limit:
                return (i, j)
    return None
