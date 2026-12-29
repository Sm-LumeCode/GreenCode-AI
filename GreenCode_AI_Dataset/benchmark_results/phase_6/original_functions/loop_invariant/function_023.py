"""LI_023: Count lines matching a fixed regex pattern.

Contract:
- Inputs: lines (list[str]), pattern (str)
- Output: int count of lines where re.search(pattern, line) is truthy.
- Note: Python caches compiled regexes internally, so hoisting re.compile may be neutral.
"""
import re


def count_regex_matches(lines, pattern):
    hits = 0
    for line in lines:
        if re.search(pattern, line):
            hits += 1
    return hits
