def weighted_row_scores(rows, weights):
    if not rows:
        return []
    total_w = sum(weights)
    norm_weights = [w / total_w for w in weights]
    scores = []
    for row in rows:
        total = 0.0
        for v, nw in zip(row, norm_weights):
            total += v * nw
        scores.append(round(total, 6))
    return scores
