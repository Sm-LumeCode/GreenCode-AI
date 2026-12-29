"""RL_011: Compute total salary budget per department in first-seen order.

Contract:
- Inputs: employees (list[dict] with 'dept': str, 'salary': int | float)
- Output: dict[str, int | float] mapping each department to total salary,
  in first-seen department order.
- Edge cases: empty employees returns {}; single employee; negative adjustments.
"""


def department_salary_totals(employees):
    totals = {}
    for emp in employees:
        dept = emp["dept"]
        if dept not in totals:
            totals[dept] = sum(e["salary"] for e in employees if e["dept"] == dept)
    return totals
