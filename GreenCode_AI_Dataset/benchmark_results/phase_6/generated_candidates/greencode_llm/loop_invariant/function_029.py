def quota_percentages(counts, quota_cfg):
    pcts = []
    target = quota_cfg["target"]
    for c in counts:
        pcts.append(round((c / target) * 100.0, 2))
    return pcts
