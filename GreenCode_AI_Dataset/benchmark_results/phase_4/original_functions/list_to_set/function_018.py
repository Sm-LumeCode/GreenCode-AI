"""LTS_018: Count distinct word n-grams excluding banned n-grams.

Contract:
- Inputs: tokens (list[str]), n (int), banned_ngrams (list[tuple[str, ...]])
- Output: int count of distinct n-grams not present in banned_ngrams.
- Edge cases: n <= 0 raises ValueError; len(tokens) < n returns 0; empty banned.
"""


def count_allowed_ngrams(tokens, n, banned_ngrams):
    if n <= 0:
        raise ValueError("n must be positive")
    if len(tokens) < n:
        return 0
    seen = []
    for i in range(len(tokens) - n + 1):
        gram = tuple(tokens[i:i + n])
        if gram not in banned_ngrams and gram not in seen:
            seen.append(gram)
    return len(seen)
