# Initialize attendance counts for each student in original order
counts = {student: 0 for student in students}
# Iterate over each session once, increment counts for present students
for session in sessions:
    for present in session:
        if present in counts:
            counts[present] += 1
# Compute rates, handling division by zero when no sessions
rates = {student: (counts[student] / len(sessions) if sessions else 0.0) for student in students}
return rates