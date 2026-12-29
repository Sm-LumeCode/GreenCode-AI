totals = {}
for emp in employees:
    dept = emp["dept"]
    if dept not in totals:
        totals[dept] = 0
    totals[dept] += emp["salary"]
return totals
