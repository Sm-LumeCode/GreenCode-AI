def count_allowed_ngrams(tokens, n, banned_ngrams):
    if n <= 0:
        raise ValueError("n must be positive")
    if len(tokens) < n:
        return 0
    banned = set(banned_ngrams)
    seen = set()
    for i in range(len(tokens) - n + 1):
        gram = tuple(tokens[i:i + n])
        if gram not in banned:
            seen.add(gram)
    return len(seen)
