def all_keys_present(required_keys, present_keys):
    present = set(present_keys)
    for key in required_keys:
        if key not in present:
            return False
    return True
