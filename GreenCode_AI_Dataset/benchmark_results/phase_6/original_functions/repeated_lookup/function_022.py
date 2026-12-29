"""RL_022: Find the first repeated word in a sentence (case-sensitive).

Contract:
- Inputs: words (list[str])
- Output: str (first word whose total count > 1) or None.
- Note: Early exit when a repeated word is near the front.
"""


def first_repeated_word(words):
    for w in words:
        if words.count(w) > 1:
            return w
    return None
