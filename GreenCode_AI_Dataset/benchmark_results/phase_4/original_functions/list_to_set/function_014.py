"""LTS_014: Partition records into retained and excluded by record ID.

Contract:
- Inputs: records (list[dict]), exclude_ids (list[str])
- Output: tuple (retained, excluded) preserving input order and duplicates.
- Edge cases: empty records, empty exclude_ids, missing 'id' key raises KeyError.
"""


def partition_records_by_id(records, exclude_ids):
    retained = []
    excluded = []
    for rec in records:
        if rec["id"] in exclude_ids:
            excluded.append(rec)
        else:
            retained.append(rec)
    return retained, excluded
