def unique_flags_ordered(flags):
    seen = set()
    out = []
    for flag in flags:
        if flag not in seen:
            seen.add(flag)
            out.append(flag)
    return out
