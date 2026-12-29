def find_first_available_slot(candidate_slots, booked_slots):
    booked = set(booked_slots)
    for slot in candidate_slots:
        if slot not in booked:
            return slot
    return None
