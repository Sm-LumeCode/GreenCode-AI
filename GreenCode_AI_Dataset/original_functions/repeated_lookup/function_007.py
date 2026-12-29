# Assign competition ranks to scores.
def competition_ranks(scores):
    """Rank scores from highest to lowest (1, 2, 2, 4 style)."""
    ordered = sorted(scores, reverse=True)
    return [ordered.index(score) + 1 for score in scores]
