def filter_by_single_ext(filenames, ext):
    kept = []
    suffix = ext.strip().lower()
    for name in filenames:
        if name.lower().endswith(suffix):
            kept.append(name)
    return kept
