targets_set = set(enabled_pairs)
    return [row for row in records if (row["site"], row["sensor"]) in targets_set]