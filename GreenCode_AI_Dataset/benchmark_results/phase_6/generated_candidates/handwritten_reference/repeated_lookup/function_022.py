from collections import Counter


def first_repeated_word(words):
    counts = Counter(words)
    for w in words:
        if counts[w] > 1:
            return w
    return None
