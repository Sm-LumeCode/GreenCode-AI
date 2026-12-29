# Handwritten reference v2 for LI_001: hoist only for a list of exact ints/floats.
def normalize_scores(scores):
    """Express each score as a percentage of the maximum score."""
    result = []
    if type(scores) is list and all(type(s) is int or type(s) is float for s in scores):
        if scores:
            highest = max(scores)
            for score in scores:
                result.append(score * 100 / highest)
        return result
    for score in scores:
        result.append(score * 100 / max(scores))
    return result
