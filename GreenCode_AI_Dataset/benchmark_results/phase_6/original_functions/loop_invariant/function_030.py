"""LI_030: Prefix numeric IDs with a padded zero-width template string.

Contract:
- Inputs: ids (list[int]), prefix (str), width (int)
- Output: list[str] of f"{prefix.upper()}-{i:0{width}d}".
"""


def format_padded_ids(ids, prefix, width):
    out = []
    for item_id in ids:
        tag = prefix.strip().upper()
        out.append(f"{tag}-{item_id:0{width}d}")
    return out
