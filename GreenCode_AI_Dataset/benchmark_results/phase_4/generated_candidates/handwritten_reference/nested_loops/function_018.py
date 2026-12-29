from bisect import bisect_right


def count_strictly_higher_scores(scores):
    if not scores:
        return []
    ordered = sorted(scores)
    n = len(ordered)
    return [n - bisect_right(ordered, s) for s in scores]
