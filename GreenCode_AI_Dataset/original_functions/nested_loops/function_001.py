# Find every index pair whose values add to a target.
def pairs_with_sum(numbers, target):
    """Return all index pairs (i, j), i < j, with numbers[i] + numbers[j] == target."""
    pairs = []
    for i in range(len(numbers)):
        for j in range(i + 1, len(numbers)):
            if numbers[i] + numbers[j] == target:
                pairs.append((i, j))
    return pairs
