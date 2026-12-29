def resolve_archive_profiles(records, profile_table):
    """Resolve archive profile names from a string-keyed table."""
    names = []
    for record in records:
        key = record["archive_code"]
        if key in profile_table:
            names.append(profile_table[key])
        else:
            names.append(None)
    return names
