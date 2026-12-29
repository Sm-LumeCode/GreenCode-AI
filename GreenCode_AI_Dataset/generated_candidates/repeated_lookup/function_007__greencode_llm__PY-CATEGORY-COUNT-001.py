def competition_ranks(scores):
    """Rank scores from highest to lowest (1, 2, 2, 4 style)."""
    # Create a mapping from score to its rank using the first occurrence in the sorted list.
    ordered = sorted(scores, reverse=True)
    rank_map = {}
    for idx, score in enumerate(ordered, start=1):
        if score not in rank_map:
            rank_map[score] = idx
    return [rank_map[score] for score in scores]