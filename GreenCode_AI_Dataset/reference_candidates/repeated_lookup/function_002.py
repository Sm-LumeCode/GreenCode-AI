# Find the first non-repeating character.
def first_unique_char(text):
    """Return the first character that occurs exactly once, else None."""
    counts = {}
    for char in text:
        counts[char] = counts.get(char, 0) + 1
    for char in text:
        if counts[char] == 1:
            return char
    return None
