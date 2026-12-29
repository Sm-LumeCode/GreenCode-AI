def find_first_duplicate_session(sessions):
    seen = set()
    for pair in sessions:
        if pair in seen:
            return pair
        seen.add(pair)
    return None
