# Handwritten reference v2 for LTS_004: set lookup only where it cannot change behaviour.
def missing_prerequisites(course_prereqs, completed):
    """Map each blocked course to the prerequisites not yet completed."""
    exact = (type(course_prereqs) is dict and type(completed) is list
             and all(type(item) is str for item in completed))
    done = set(completed) if exact else None
    report = {}
    for course, prereqs in course_prereqs.items():
        fast = exact and type(prereqs) is list
        missing = []
        for prereq in prereqs:
            if prereq not in (done if fast and type(prereq) is str else completed):
                missing.append(prereq)
        if missing:
            report[course] = missing
    return report
