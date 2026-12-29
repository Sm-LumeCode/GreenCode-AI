# Report missing prerequisites for each course.
def missing_prerequisites(course_prereqs, completed):
    """Map each blocked course to the prerequisites not yet completed."""
    report = {}
    for course, prereqs in course_prereqs.items():
        missing = []
        for prereq in prereqs:
            if prereq not in completed:
                missing.append(prereq)
        if missing:
            report[course] = missing
    return report
