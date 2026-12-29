"""LTS_020: Deduplicate error codes while preserving last-seen order.

Contract:
- Inputs: error_codes (list[str])
- Output: list[str] of unique error codes ordered by their last appearance.
- Edge cases: empty list, single element, all identical, all unique.
"""


def deduplicate_keep_last(error_codes):
    seen = []
    for code in reversed(error_codes):
        if code not in seen:
            seen.append(code)
    seen.reverse()
    return seen
