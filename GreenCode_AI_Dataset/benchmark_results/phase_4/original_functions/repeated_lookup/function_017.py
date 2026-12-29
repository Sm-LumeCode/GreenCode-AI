"""RL_017: Check whether two strings are character-frequency permutations.

Contract:
- Inputs: first (str), second (str)
- Output: bool (True iff same length and identical character multiplicities).
- Case-sensitive; spaces and punctuation count as characters.
- Note: Fast C-level str.count can outperform Counter for small alphabets.
"""


def are_permutations(first, second):
    if len(first) != len(second):
        return False
    for ch in first:
        if first.count(ch) != second.count(ch):
            return False
    return True
