def can_build_note(note, magazine):
    """Return True if magazine supplies every character in note."""
    from collections import Counter
    note_counts = Counter(note)
    mag_counts = Counter(magazine)
    for char, cnt in note_counts.items():
        if cnt > mag_counts.get(char, 0):
            return False
    return True