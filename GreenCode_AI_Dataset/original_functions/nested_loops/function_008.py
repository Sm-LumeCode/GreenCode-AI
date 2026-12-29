# Largest sum of any contiguous run of daily profits.
def best_profit_streak(profits):
    """Return the maximum sum over all non-empty contiguous runs (0 if empty)."""
    if not profits:
        return 0
    best = profits[0]
    for start in range(len(profits)):
        running = 0
        for end in range(start, len(profits)):
            running += profits[end]
            best = max(best, running)
    return best
