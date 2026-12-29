import re


def filter_words_with_substrings(words, forbidden):
    if not words or not forbidden:
        return []
    pattern = re.compile("|".join(re.escape(sub) for sub in forbidden))
    return [word for word in words if pattern.search(word)]
