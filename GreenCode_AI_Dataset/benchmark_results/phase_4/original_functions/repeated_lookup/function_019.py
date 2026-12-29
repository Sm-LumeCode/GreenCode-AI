"""RL_019: Map numeric scores to letter grades using parallel bracket definitions.

Contract:
- Inputs: scores (list[int | float]),
          brackets (list[tuple[int | float, str]] as (min_score, grade))
- Output: list[str] of grades aligned with scores. For each score, selects the
  grade of the FIRST bracket in brackets where score >= min_score, or 'F' if
  none matches.
- Edge cases: empty scores returns []; empty brackets yields all 'F'.
"""


def assign_letter_grades(scores, brackets):
    grades = []
    for score in scores:
        letter = "F"
        for min_score, label in brackets:
            if score >= min_score:
                letter = label
                break
        grades.append(letter)
    return grades
