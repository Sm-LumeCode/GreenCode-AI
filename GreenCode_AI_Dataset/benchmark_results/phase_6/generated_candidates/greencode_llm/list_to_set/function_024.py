def find_first_disallowed_char(token, disallowed_chars):
    disallowed_set = set(disallowed_chars)
    for ch in token:
        if ch in disallowed_set:
            return ch
    return None
