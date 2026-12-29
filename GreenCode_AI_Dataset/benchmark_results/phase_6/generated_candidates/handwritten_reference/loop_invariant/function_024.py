def scale_by_length(items):
    if not items:
        return []
    n = len(items)
    return [round(x / n, 6) for x in items]
