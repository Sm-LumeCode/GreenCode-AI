"""LTS_029: Collect items from primary list that are absent from an ignore list.

Contract:
- Inputs: items (list[str]), ignore_list (list[str])
- Output: list[str] preserving order and duplicates.
"""


def exclude_ignored_items(items, ignore_list):
    kept = []
    for item in items:
        if item not in ignore_list:
            kept.append(item)
    return kept
