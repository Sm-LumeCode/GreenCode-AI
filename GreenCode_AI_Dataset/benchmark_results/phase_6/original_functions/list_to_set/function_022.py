"""LTS_022: Count schedule entries that fall on weekend day names.

Contract:
- Inputs: day_names (list[str]), weekend_days (list[str])
- Output: int count of entries in day_names matching weekend_days.
- Note: weekend_days is typically 2 items; set construction may add overhead.
"""


def count_weekend_entries(day_names, weekend_days):
    count = 0
    for day in day_names:
        if day in weekend_days:
            count += 1
    return count
