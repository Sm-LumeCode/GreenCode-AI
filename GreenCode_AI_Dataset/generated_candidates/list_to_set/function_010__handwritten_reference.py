# Length of the longest substring without repeated characters.
def longest_unique_run(text):
    """Return the length of the longest substring with no repeated character."""
    last_pos = {}
    start = 0
    best = 0
    for idx, char in enumerate(text):
        prev = last_pos.get(char, -1)
        if prev >= start:
            start = prev + 1
        last_pos[char] = idx
        run = idx - start + 1
        if run > best:
            best = run
    return best
