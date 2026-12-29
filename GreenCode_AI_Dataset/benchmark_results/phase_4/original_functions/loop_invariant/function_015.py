"""LI_015: Filter filenames matching both a regex pattern and allowed suffixes.

Contract (explicit clarification):
- Inputs: filenames (list[str]), pattern (str regex), suffixes (list[str])
- Explicitly distinguishes two loop-invariant operations:
  1. Regex compilation: compiling `pattern` via `re.compile(pattern)` instead
     of calling `re.search(pattern, name)` inside the loop.
  2. Suffix-tuple conversion: converting `suffixes` via `tuple(suffixes)`
     for `str.endswith(...)` instead of rebuilding it on every iteration.
- Output: list[str] of filenames matching BOTH conditions, preserving order
  and duplicates.
- Edge cases: empty filenames returns [] without compiling regex or reading
  suffixes; empty suffixes returns []; case-sensitive match.
- Note: Python internally caches recent regexes, so regex hoisting alone may
  show neutral speedup compared to suffix-tuple conversion.
"""
import re


def filter_matching_filenames(filenames, pattern, suffixes):
    matched = []
    for name in filenames:
        if re.search(pattern, name) and name.endswith(tuple(suffixes)):
            matched.append(name)
    return matched
