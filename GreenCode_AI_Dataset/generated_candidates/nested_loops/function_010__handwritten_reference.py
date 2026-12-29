# List pairs of words that are anagrams.
def anagram_pairs(words):
    """Return every (words[i], words[j]), i < j, that use the same letters."""
    if not isinstance(words, (list, tuple)):
        words = list(words)
    groups = {}
    for idx, word in enumerate(words):
        sig = (len(word), "".join(sorted(word)))
        bucket = groups.get(sig)
        if bucket is None:
            groups[sig] = [(idx, word)]
        else:
            bucket.append((idx, word))
    indexed_pairs = []
    for bucket in groups.values():
        m = len(bucket)
        if m < 2:
            continue
        for a in range(m):
            idx_a, word_a = bucket[a]
            for b in range(a + 1, m):
                idx_b, word_b = bucket[b]
                indexed_pairs.append((idx_a, idx_b, word_a, word_b))
    indexed_pairs.sort(key=lambda item: (item[0], item[1]))
    return [(w1, w2) for _, _, w1, w2 in indexed_pairs]
