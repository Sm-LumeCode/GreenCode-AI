def quota_percentages(counts, quota_cfg):
    if not counts:
        return []
    target = quota_cfg["target"]
    return [round((c / target) * 100.0, 2) for c in counts]
