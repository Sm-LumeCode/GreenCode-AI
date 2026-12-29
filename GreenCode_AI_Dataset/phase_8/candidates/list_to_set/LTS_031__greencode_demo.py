def function_031(records, enabled_pairs):
    """Filter telemetry records by enabled (site, sensor) pairs."""
    enabled_pairs_set = set(enabled_pairs)
    return [row for row in records if (row["site"], row["sensor"]) in enabled_pairs_set]