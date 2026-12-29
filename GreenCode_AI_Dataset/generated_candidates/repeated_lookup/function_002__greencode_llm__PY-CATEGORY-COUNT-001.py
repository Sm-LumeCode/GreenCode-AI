def first_unique_char(text):
    """Return the first character that occurs exactly once, else None."""
    counts = {}
    for ch in text:
        counts[ch] = counts.get(ch, 0) + 1
    for ch in text:
        if counts[ch] == 1:
            return ch
    return None