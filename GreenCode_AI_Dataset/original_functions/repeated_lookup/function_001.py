# Count how often each word occurs.
def word_frequencies(words):
    """Return how many times each word appears."""
    frequencies = {}
    for word in words:
        frequencies[word] = words.count(word)
    return frequencies
