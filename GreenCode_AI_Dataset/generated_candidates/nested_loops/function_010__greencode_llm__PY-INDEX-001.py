def anagram_pairs(words):
    """Return every (words[i], words[j]), i < j, that use the same letters."""
    # Build a mapping from the canonical sorted representation to the list of words
    canonical_map = {}
    for w in words:
        key = ''.join(sorted(w))
        canonical_map.setdefault(key, []).append(w)
    # Generate pairs from each group of anagrams
    pairs = []
    for group in canonical_map.values():
        n = len(group)
        for i in range(n):
            for j in range(i + 1, n):
                pairs.append((group[i], group[j]))
    return pairs