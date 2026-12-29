def best_profit_streak(profits):
    """Return the maximum sum over all non-empty contiguous runs (0 if empty)."""
    if not profits:
        return 0
    best = current = profits[0]
    for value in profits[1:]:
        current = max(value, current + value)
        best = max(best, current)
    return best