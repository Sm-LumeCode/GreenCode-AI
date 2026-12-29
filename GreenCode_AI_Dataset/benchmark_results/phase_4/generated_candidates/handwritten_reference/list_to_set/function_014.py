def partition_records_by_id(records, exclude_ids):
    excluded_set = set(exclude_ids)
    retained = []
    excluded = []
    for rec in records:
        if rec["id"] in excluded_set:
            excluded.append(rec)
        else:
            retained.append(rec)
    return retained, excluded
