def find_first_disallowed_char(token, disallowed_chars):
    disallowed = set(disallowed_chars)
    for ch in token:
        if ch in disallowed:
            return ch
    return None
