"""LTS_027: Strip characters belonging to a small vowel list from text.

Contract:
- Inputs: text (str), vowels (list[str])
- Output: str with characters in vowels removed.
"""


def strip_listed_chars(text, vowels):
    return "".join(ch for ch in text if ch not in vowels)
