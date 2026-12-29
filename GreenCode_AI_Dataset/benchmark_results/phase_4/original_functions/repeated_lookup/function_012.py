"""RL_012: Find the first character appearing at least k times in a string.

Contract:
- Inputs: text (str), k (int)
- Output: str (single character) or None if no character appears >= k times.
- Edge cases: k <= 0 raises ValueError; empty text returns None; k == 1
  returns text[0] if non-empty.
- Note: Early exit on fast str.count may outperform one-pass dict counting
  when the matching character appears near the start.
"""


def first_char_at_least_k(text, k):
    if k <= 0:
        raise ValueError("k must be positive")
    for ch in text:
        if text.count(ch) >= k:
            return ch
    return None
