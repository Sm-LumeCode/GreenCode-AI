def resolve_archive_profiles(records, profile_table):
    """Resolve archive profile names from a string-keyed table."""
    names = []
    cache = {}
    for record in records:
        key = record["archive_code"]
        if type(profile_table) is not dict or type(key) is not str:
            if key in profile_table:
                names.append(profile_table[key])
            else:
                names.append(None)
            continue
        if key not in cache:
            if key in profile_table:
                cache[key] = (True, profile_table[key])
            else:
                cache[key] = (False, None)
        present, value = cache[key]
        names.append(value if present else None)
    return names
