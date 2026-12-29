from collections import Counter


def has_any_unique_char(text):
    counts = Counter(text)
    for c in counts.values():
        if c == 1:
            return True
    return False
