# Check that a Sudoku row has no repeated digit.
def is_valid_sudoku_row(row):
    """Return True if nonzero entries are unique digits from 1 to 9."""
    used = []
    for value in row:
        if value == 0:
            continue
        if value < 1 or value > 9 or value in used:
            return False
        used.append(value)
    return True
