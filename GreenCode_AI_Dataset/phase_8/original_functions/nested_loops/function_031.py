def _within_one(a, b):
    if a == b:
        return True
    if abs(len(a) - len(b)) == 1:
        short, long = (a, b) if len(a) < len(b) else (b, a)
        return any(short == long[:i] + long[i + 1:] for i in range(len(long)))
    return sum(x != y for x, y in zip(a, b)) <= 1

def function_031(tokens):
    """Find token pairs with Levenshtein distance at most one."""
    out = []
    for i in range(len(tokens)):
        for j in range(i + 1, len(tokens)):
            if abs(len(tokens[i]) - len(tokens[j])) <= 1 and _within_one(tokens[i], tokens[j]):
                out.append((i, j))
    return out
