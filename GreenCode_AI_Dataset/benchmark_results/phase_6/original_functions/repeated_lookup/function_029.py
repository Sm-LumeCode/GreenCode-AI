"""RL_029: Find all characters that appear more than threshold times, in first-seen order.

Contract:
- Inputs: text (str), threshold (int)
- Output: list[str] of distinct characters with count > threshold in first-seen order.
"""


def frequent_chars_ordered(text, threshold):
    out = []
    for ch in text:
        if ch not in out and text.count(ch) > threshold:
            out.append(ch)
    return out
