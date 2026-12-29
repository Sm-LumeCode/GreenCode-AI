def count_same_charset_pairs(strings):
    """Count pairs of strings that share the exact same unique character set.

    This implementation builds a frequency map of the character sets using
    ``frozenset`` as the key.  For each distinct set of characters the number
    of index pairs is ``k * (k - 1) // 2`` where ``k`` is the frequency of that
    set.  The algorithm runs in O(N * L) time where ``L`` is the average string
    length, and uses O(N) additional memory for the map.
    """
    freq = {}
    for s in strings:
        key = frozenset(s)
        freq[key] = freq.get(key, 0) + 1
    count = 0
    for k in freq.values():
        count += k * (k - 1) // 2
    return count
