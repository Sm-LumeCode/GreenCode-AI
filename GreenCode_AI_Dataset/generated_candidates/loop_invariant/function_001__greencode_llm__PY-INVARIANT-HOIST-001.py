def normalize_scores(scores):
    """Express each score as a percentage of the maximum score."""
    result = []
    max_score = max(scores)
    for score in scores:
        result.append(score * 100 / max_score)
    return result