def election_winner(votes):
    """Return the most common vote, breaking ties by first appearance."""
    if not votes:
        return None
    # Count occurrences while preserving first‑appearance order
    counts = {}
    for v in votes:
        counts[v] = counts.get(v, 0) + 1
    # Determine the highest count
    max_count = max(counts.values())
    # Return the first vote that reaches the maximum count
    for v in votes:
        if counts[v] == max_count:
            return v