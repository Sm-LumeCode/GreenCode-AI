# Scale scores relative to the highest score.
def normalize_scores(scores):
    """Express each score as a percentage of the maximum score."""
    result = []
    for score in scores:
        result.append(score * 100 / max(scores))
    return result
