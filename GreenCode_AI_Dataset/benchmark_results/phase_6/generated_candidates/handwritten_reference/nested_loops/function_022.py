def first_shared_element(list_a, list_b):
    b_set = set(list_b)
    for a in list_a:
        if a in b_set:
            return a
    return None
