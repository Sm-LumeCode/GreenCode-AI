# Autocomplete several prefixes against a vocabulary.
def autocomplete(queries, vocabulary):
    """Map each prefix in queries to the vocabulary words starting with it."""
    if not isinstance(vocabulary, (list, tuple)):
        vocabulary = list(vocabulary)
    if not isinstance(queries, (list, tuple)):
        queries = list(queries)
    if not queries:
        return {}
    prefix_lengths = sorted({len(p) for p in queries})
    index = {length: {} for length in prefix_lengths}
    for word in vocabulary:
        wlen = len(word)
        for length in prefix_lengths:
            if wlen >= length:
                key = word[:length]
                bucket = index[length].get(key)
                if bucket is None:
                    index[length][key] = [word]
                else:
                    bucket.append(word)
    suggestions = {}
    for prefix in queries:
        suggestions[prefix] = list(index[len(prefix)].get(prefix, []))
    return suggestions
