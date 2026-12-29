def all_keys_present(required_keys, present_keys):
    present_set = set(present_keys)
    for key in required_keys:
        if key not in present_set:
            return False
    return True
