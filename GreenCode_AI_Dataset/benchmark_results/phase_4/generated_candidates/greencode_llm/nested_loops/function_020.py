result = {}
# Pre-sort words to enable binary search for matching prefixes
sorted_words = sorted(words)
for q in queries:
    if q in result:
        continue
    # Find leftmost index where words start with q
    lo = 0
    hi = len(sorted_words)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_words[mid].startswith(q):
            hi = mid
        else:
            if sorted_words[mid] < q:
                lo = mid + 1
            else:
                hi = mid
    start = lo
    # Find rightmost index
    lo = 0
    hi = len(sorted_words)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_words[mid].startswith(q):
            lo = mid + 1
        else:
            if sorted_words[mid] < q:
                lo = mid + 1
            else:
                hi = mid
    end = lo
    matched = sorted_words[start:end]
    if not matched:
        result[q] = ""
        continue
    # Compute LCP of matched words
    prefix = matched[0]
    for w in matched[1:]:
        limit = min(len(prefix), len(w))
        idx = 0
        while idx < limit and prefix[idx] == w[idx]:
            idx += 1
        prefix = prefix[:idx]
        if not prefix:
            break
    result[q] = prefix
return result
