# List pairs of words that are anagrams.
def anagram_pairs(words):
    """Return every (words[i], words[j]), i < j, that use the same letters."""
    pairs = []
    for i, first in enumerate(words):
        for second in words[i + 1:]:
            if len(first) == len(second) and sorted(first) == sorted(second):
                pairs.append((first, second))
    return pairs
