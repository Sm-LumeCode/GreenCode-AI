"""LTS_026: Deduplicate short feature flag lists while keeping first-seen order.

Contract:
- Inputs: flags (list[str])
- Output: list[str] of unique flags in first-seen order.
- Note: For short lists, companion set allocation can outweigh linear scan.
"""


def unique_flags_ordered(flags):
    out = []
    for flag in flags:
        if flag not in out:
            out.append(flag)
    return out
