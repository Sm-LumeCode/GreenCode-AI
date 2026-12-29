# Length of the longest substring without repeated characters.
def longest_unique_run(text):
    """Return the length of the longest substring with no repeated character."""
    window = []
    best = 0
    for char in text:
        while char in window:
            window.pop(0)
        window.append(char)
        best = max(best, len(window))
    return best
