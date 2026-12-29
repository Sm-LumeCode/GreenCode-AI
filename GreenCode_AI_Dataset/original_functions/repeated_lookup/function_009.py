# Check whether a note can be cut from magazine letters.
def can_build_note(note, magazine):
    """Return True if magazine supplies every character in note."""
    for char in set(note):
        if note.count(char) > magazine.count(char):
            return False
    return True
