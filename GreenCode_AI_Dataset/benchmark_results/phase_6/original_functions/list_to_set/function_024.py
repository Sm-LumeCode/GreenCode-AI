"""LTS_024: Find the first disallowed character in a token string.

Contract:
- Inputs: token (str), disallowed_chars (list[str])
- Output: str (first character in token that is in disallowed_chars) or None.
- Note: Early exit on invalid tokens may make set conversion slower.
"""


def find_first_disallowed_char(token, disallowed_chars):
    for ch in token:
        if ch in disallowed_chars:
            return ch
    return None
