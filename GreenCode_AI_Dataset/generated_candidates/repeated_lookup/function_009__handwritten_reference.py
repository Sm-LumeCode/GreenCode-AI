# Check whether a note can be cut from magazine letters.
from collections import Counter


def can_build_note(note, magazine):
    """Return True if magazine supplies every character in note."""
    if not note:
        return True
    mag_counts = Counter(magazine)
    for char, needed in Counter(note).items():
        if needed > mag_counts.get(char, 0):
            return False
    return True
