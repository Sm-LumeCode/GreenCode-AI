# Assign competition ranks to scores.
def competition_ranks(scores):
    """Rank scores from highest to lowest (1, 2, 2, 4 style)."""
    if not isinstance(scores, (list, tuple)):
        scores = list(scores)
    ordered = sorted(scores, reverse=True)
    rank_map = {}
    for idx, score in enumerate(ordered):
        try:
            if score not in rank_map:
                rank_map[score] = idx + 1
        except TypeError:
            return [ordered.index(s) + 1 for s in scores]
    return [rank_map[score] for score in scores]
