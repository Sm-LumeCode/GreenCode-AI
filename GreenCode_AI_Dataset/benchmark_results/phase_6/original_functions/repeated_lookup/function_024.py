"""RL_024: Check whether any character in a string appears exactly once.

Contract:
- Inputs: text (str)
- Output: bool (True if at least one character has count == 1).
- Note: Early exit on C-level str.count can outperform full Counter construction.
"""


def has_any_unique_char(text):
    for ch in text:
        if text.count(ch) == 1:
            return True
    return False
