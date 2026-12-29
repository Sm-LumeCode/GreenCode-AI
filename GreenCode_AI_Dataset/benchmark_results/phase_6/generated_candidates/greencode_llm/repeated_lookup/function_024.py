from collections import Counter


def has_any_unique_char(text):
    counts = Counter(text)
    return any(v == 1 for v in counts.values())
