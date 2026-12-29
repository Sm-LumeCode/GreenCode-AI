def deduplicate_keep_last(error_codes):
    seen_set = set()
    out = []
    for code in reversed(error_codes):
        if code not in seen_set:
            seen_set.add(code)
            out.append(code)
    out.reverse()
    return out
