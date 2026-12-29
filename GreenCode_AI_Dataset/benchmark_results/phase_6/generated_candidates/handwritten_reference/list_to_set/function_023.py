def filter_alerts_by_severity(alerts, target_levels):
    targets = set(target_levels)
    return [msg for level, msg in alerts if level in targets]
