"""RL_028: Increment hit counters in an existing stats dict.

Contract:
- Inputs: stats (dict[str, int]), keys (list[str])
- Output: mutates and returns stats.
- Note: Dict lookup is already O(1); switching to .get() is a micro-optimization.
"""


def increment_hit_counters(stats, keys):
    for k in keys:
        if k in stats:
            stats[k] = stats[k] + 1
        else:
            stats[k] = 1
    return stats
