def function_031(records, enabled_pairs):
    """Filter telemetry records by enabled (site, sensor) pairs."""
    return [row for row in records if (row["site"], row["sensor"]) in enabled_pairs]
