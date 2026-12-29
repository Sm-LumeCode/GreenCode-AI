def first_priority_index(items, priority_tags):
    tags = set(priority_tags)
    for idx, item in enumerate(items):
        if item in tags:
            return idx
    return -1
