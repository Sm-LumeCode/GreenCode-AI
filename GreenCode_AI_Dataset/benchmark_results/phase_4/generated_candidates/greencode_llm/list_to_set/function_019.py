def find_first_available_slot(candidate_slots, booked_slots):
    booked_set = set(booked_slots)
    for slot in candidate_slots:
        if slot not in booked_set:
            return slot
    return None
