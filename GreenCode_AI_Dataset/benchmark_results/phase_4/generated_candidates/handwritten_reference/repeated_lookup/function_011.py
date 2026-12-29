def department_salary_totals(employees):
    totals = {}
    for emp in employees:
        dept = emp["dept"]
        totals[dept] = totals.get(dept, 0) + emp["salary"]
    return totals
