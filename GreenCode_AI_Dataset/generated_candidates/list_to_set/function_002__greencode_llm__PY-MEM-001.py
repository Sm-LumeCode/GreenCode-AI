seen_set = set()
    seen = []
    for item in items:
        if item not in seen_set:
            seen_set.add(item)
            seen.append(item)
    return seen