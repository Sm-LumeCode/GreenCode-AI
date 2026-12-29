# Handwritten reference v2 for RL_001: one pass only for a list of exact strings.
def word_frequencies(words):
    """Return how many times each word appears."""
    frequencies = {}
    if type(words) is list and all(type(word) is str for word in words):
        for word in words:
            frequencies[word] = frequencies.get(word, 0) + 1
        return frequencies
    for word in words:
        frequencies[word] = words.count(word)
    return frequencies
