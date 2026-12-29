# Handwritten reference v2 for NL_001: index map for exact ints, original loop otherwise.
from bisect import bisect_right


def pairs_with_sum(numbers, target):
    """Return all index pairs (i, j), i < j, with numbers[i] + numbers[j] == target."""
    pairs = []
    if (type(numbers) in (list, tuple) and type(target) is int
            and all(type(value) is int for value in numbers)):
        positions = {}
        for index, value in enumerate(numbers):
            positions.setdefault(value, []).append(index)
        for i, value in enumerate(numbers):
            matches = positions.get(target - value)
            if matches:
                for j in matches[bisect_right(matches, i):]:
                    pairs.append((i, j))
        return pairs
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if numbers[i] + numbers[j] == target:
                pairs.append((i, j))
    return pairs
