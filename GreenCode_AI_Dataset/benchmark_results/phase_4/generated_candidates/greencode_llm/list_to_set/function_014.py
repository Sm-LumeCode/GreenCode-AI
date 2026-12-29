exclude_set = set(exclude_ids)
    for rec in records:
        if rec["id"] in exclude_set:
            excluded.append(rec)
        else:
            retained.append(rec)
