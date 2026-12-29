"""LTS_030: Find index of the first item matching any priority tag.

Contract:
- Inputs: items (list[str]), priority_tags (list[str])
- Output: int index of first match, or -1 if none matches.
"""


def first_priority_index(items, priority_tags):
    for idx, item in enumerate(items):
        if item in priority_tags:
            return idx
    return -1
