# Remove a handful of stop words from a sentence.
def remove_stopwords(sentence):
    """Lowercase a sentence, split on whitespace and drop common stop words."""
    stopwords = ["a", "an", "the", "of", "to"]
    return [word for word in sentence.lower().split() if word not in stopwords]
