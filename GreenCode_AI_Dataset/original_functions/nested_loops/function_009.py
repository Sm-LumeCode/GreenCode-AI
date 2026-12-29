# Autocomplete several prefixes against a vocabulary.
def autocomplete(queries, vocabulary):
    """Map each prefix in queries to the vocabulary words starting with it."""
    suggestions = {}
    for prefix in queries:
        matches = []
        for word in vocabulary:
            if word.startswith(prefix):
                matches.append(word)
        suggestions[prefix] = matches
    return suggestions
