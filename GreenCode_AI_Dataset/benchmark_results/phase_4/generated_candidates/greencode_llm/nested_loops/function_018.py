sorted_scores = sorted(scores)
n = len(scores)
counts = []
for s in scores:
    # bisect_right gives insertion point to the right of any existing entries of s
    pos = bisect.bisect_right(sorted_scores, s)
    # all elements after pos are strictly greater
    counts.append(n - pos)
return counts
