"""LI_028: Filter filenames whose extension matches a single lowercase suffix.

Contract:
- Inputs: filenames (list[str]), ext (str)
- Output: list[str] matching normalized lowercase suffix.
"""


def filter_by_single_ext(filenames, ext):
    kept = []
    for name in filenames:
        suffix = ext.strip().lower()
        if name.lower().endswith(suffix):
            kept.append(name)
    return kept
