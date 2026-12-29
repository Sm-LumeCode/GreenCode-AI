# Find the first non-repeating character.
def first_unique_char(text):
    """Return the first character that occurs exactly once, else None."""
    for char in text:
        if text.count(char) == 1:
            return char
    return None
