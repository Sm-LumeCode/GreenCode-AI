# Largest sum of any contiguous run of daily profits.
def best_profit_streak(profits):
    """Return the maximum sum over all non-empty contiguous runs (0 if empty)."""
    if not profits:
        return 0
    best = profits[0]
    running = 0
    for value in profits:
        running += value
        if running > best:
            best = running
        if running < 0:
            running = 0
    return best
