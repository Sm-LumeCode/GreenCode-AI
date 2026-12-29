def count_weekend_entries(day_names, weekend_days):
    weekend_set = set(weekend_days)
    count = 0
    for day in day_names:
        if day in weekend_set:
            count += 1
    return count
