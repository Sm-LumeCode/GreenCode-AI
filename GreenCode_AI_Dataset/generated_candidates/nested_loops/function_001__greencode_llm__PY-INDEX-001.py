def pairs_with_sum(numbers, target):
    """Return all index pairs (i, j), i < j, with numbers[i] + numbers[j] == target."""
    pairs = []
    # Map each number to the list of indices seen so far
    seen = {}
    for j, num in enumerate(numbers):
        complement = target - num
        if complement in seen:
            for i in seen[complement]:
                pairs.append((i, j))
        seen.setdefault(num, []).append(j)
    return pairs