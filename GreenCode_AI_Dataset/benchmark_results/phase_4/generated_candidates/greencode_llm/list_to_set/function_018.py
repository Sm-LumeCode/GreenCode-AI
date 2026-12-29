if n <= 0:
    raise ValueError("n must be positive")
if len(tokens) < n:
    return 0
banned_set = set(banned_ngrams)
seen_set = set()
for i in range(len(tokens) - n + 1):
    gram = tuple(tokens[i:i + n])
    if gram not in banned_set and gram not in seen_set:
        seen_set.add(gram)
return len(seen_set)
