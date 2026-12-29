"""LTS_011: Extract mentioned @handles that are not in a muted list.

Contract:
- Inputs: text (str), muted_handles (list[str])
- Output: list[str] of mentioned handles (without leading '@', lowercased) in
  appearance order, preserving duplicates.
- Edge cases: empty text, empty muted list, punctuation after handle,
  bare '@' ignored, case-insensitive matching.
"""


def extract_active_mentions(text, muted_handles):
    mentions = []
    for raw in text.split():
        if raw.startswith("@") and len(raw) > 1:
            handle = raw[1:].rstrip(".,!?;:)\"'").lower()
            if handle and handle not in muted_handles:
                mentions.append(handle)
    return mentions
