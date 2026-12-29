priority_set = set(priority_tags)
    for idx, item in enumerate(items):
        if item in priority_set:
            return idx
    return -1
