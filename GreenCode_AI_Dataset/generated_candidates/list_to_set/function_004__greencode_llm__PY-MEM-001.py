completed_set = set(completed)
for course, prereqs in course_prereqs.items():
    missing = []
    for prereq in prereqs:
        if prereq not in completed_set:
            missing.append(prereq)
    if missing:
        report[course] = missing