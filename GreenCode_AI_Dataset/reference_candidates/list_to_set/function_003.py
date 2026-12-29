# Remove a handful of stop words from a sentence.
_STOPWORDS = frozenset({"a", "an", "the", "of", "to"})


def remove_stopwords(sentence):
    """Lowercase a sentence, split on whitespace and drop common stop words."""
    return [word for word in sentence.lower().split() if word not in _STOPWORDS]
