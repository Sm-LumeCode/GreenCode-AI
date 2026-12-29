def summarize_frequency_cache(keys, max_hits_threshold):
    if max_hits_threshold < 0:
        raise ValueError("max_hits_threshold must be non-negative")
    hits = 0
    misses = 0
    evicted_misses = 0
    counts = {}
    for k in keys:
        prior = counts.get(k, 0)
        counts[k] = prior + 1
        if prior == 0:
            misses += 1
        elif prior <= max_hits_threshold:
            hits += 1
        else:
            evicted_misses += 1
    return {"hit": hits, "miss": misses, "evicted_miss": evicted_misses, "counts": counts}
