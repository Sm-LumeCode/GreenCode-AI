def function_033(regions, quotas):
    """Aggregate per-region quota remaining from a list of quota rows."""
    # Build a mapping from region to the cumulative quota.
    index = {}
    for row_region, quota in quotas:
        index.setdefault(row_region, 0)
        index[row_region] += quota
    # Preserve the order of the input regions.
    out = []
    for region in regions:
        out.append(index.get(region, 0))
    return out