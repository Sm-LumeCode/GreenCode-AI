# List pairs of words that are anagrams.
def anagram_pairs(words):
    """Return every (words[i], words[j]), i < j, that use the same letters."""
    pairs = []
    seen = set()
    seen_duplicates = set()
    for i, first in enumerate(words):
        if first in seen and first not in seen_duplicates:
            duplicates.append(first)
            seen_duplicates.add(first)
        seen.add(first)
    return pairs
