from collections import Counter


def first_char_at_least_k(text, k):
    if k <= 0:
        raise ValueError("k must be positive")
    counts = Counter(text)
    for ch in text:
        if counts[ch] >= k:
            return ch
    return None
