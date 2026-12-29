def increment_hit_counters(stats, keys):
    for k in keys:
        stats[k] = stats.get(k, 0) + 1
    return stats
