# Compute each student's attendance rate.
def attendance_rates(students, sessions):
    """Return the fraction of sessions in which each student was present."""
    if not isinstance(sessions, (list, tuple)):
        sessions = list(sessions)
    total_sessions = len(sessions)
    if total_sessions == 0:
        return {student: 0.0 for student in students}
    counts = {}
    for present in sessions:
        try:
            unique_present = set(present)
            for student in unique_present:
                counts[student] = counts.get(student, 0) + 1
        except TypeError:
            seen_in_session = []
            for student in present:
                if student not in seen_in_session:
                    seen_in_session.append(student)
            for student in seen_in_session:
                try:
                    counts[student] = counts.get(student, 0) + 1
                except TypeError:
                    pass
    rates = {}
    for student in students:
        try:
            attended = counts.get(student, 0)
        except TypeError:
            attended = sum(1 for present in sessions if student in present)
        rates[student] = attended / total_sessions
    return rates
