# Length of the longest substring without repeated characters.

def longest_unique_run(text):
    """Return the length of the longest substring with no repeated character."""
    last_seen = {}
    start = 0
    best = 0
    for i, char in enumerate(text):
        if char in last_seen and last_seen[char] >= start:
            start = last_seen[char] + 1
        last_seen[char] = i
        best = max(best, i - start + 1)
    return best