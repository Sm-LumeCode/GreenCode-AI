"""NL_027: Check if any word in a batch contains any forbidden substring.

Contract:
- Inputs: words (list[str]), forbidden (list[str])
- Output: list[str] of words containing at least one forbidden substring, in order.
- Note: C-level 'sub in word' with small forbidden lists is hard to beat.
"""


def filter_words_with_substrings(words, forbidden):
    flagged = []
    for word in words:
        for sub in forbidden:
            if sub in word:
                flagged.append(word)
                break
    return flagged
