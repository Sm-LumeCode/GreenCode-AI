# Compute each student's attendance rate.
def attendance_rates(students, sessions):
    """Return the fraction of sessions in which each student was present."""
    rates = {}
    for student in students:
        present_set = set(present)
        attended = sum(1 for present in sessions if student in present_set)
        rates[student] = attended / len(sessions) if sessions else 0.0
    return rates
