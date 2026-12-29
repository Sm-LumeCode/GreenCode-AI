"""RL_018: Simulate a frequency-capped cache hit/miss summary.

Contract (explicit clarification):
- Inputs: keys (list[str]), max_hits_threshold (int)
- Behavior for each key k in keys processed sequentially:
  - Let prior = number of times k has already been accessed before this step.
  - If prior == 0: classify as 'miss' (first access, cold miss).
  - Else if prior <= max_hits_threshold: classify as 'hit' (served from cache).
  - Else (prior > max_hits_threshold): classify as 'evicted_miss' (frequency
    cap exceeded, treated as evicted/re-fetched miss).
  - Always increment total access count for k by 1.
- Output: dict with keys 'hit', 'miss', 'evicted_miss', 'counts' (dict[str, int]).
- Edge cases: max_hits_threshold < 0 raises ValueError; empty keys returns
  {'hit': 0, 'miss': 0, 'evicted_miss': 0, 'counts': {}}.
"""


def summarize_frequency_cache(keys, max_hits_threshold):
    if max_hits_threshold < 0:
        raise ValueError("max_hits_threshold must be non-negative")
    hits = 0
    misses = 0
    evicted_misses = 0
    counts = {}
    for k in keys:
        if k in counts:
            prior = counts[k]
            counts[k] = counts[k] + 1
        else:
            prior = 0
            counts[k] = 1
        if prior == 0:
            misses += 1
        elif prior <= max_hits_threshold:
            hits += 1
        else:
            evicted_misses += 1
    return {"hit": hits, "miss": misses, "evicted_miss": evicted_misses, "counts": counts}
