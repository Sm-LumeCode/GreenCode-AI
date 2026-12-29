"""LTS_019: Find the first candidate time slot that is not already booked.

Contract:
- Inputs: candidate_slots (list[str]), booked_slots (list[str])
- Output: str (first unbooked slot) or None if all candidate slots are booked.
- Edge cases: empty candidate_slots returns None; empty booked_slots returns
  candidate_slots[0].
- Note: Early exit can make set building slower when the first slot is free.
"""


def find_first_available_slot(candidate_slots, booked_slots):
    for slot in candidate_slots:
        if slot not in booked_slots:
            return slot
    return None
