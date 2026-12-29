"""RL_026: Check whether every character in needle appears at least as often in haystack.

Contract:
- Inputs: needle (str), haystack (str)
- Output: bool.
"""


def covers_char_counts(needle, haystack):
    for ch in needle:
        if needle.count(ch) > haystack.count(ch):
            return False
    return True
