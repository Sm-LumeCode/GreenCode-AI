def filter_by_single_ext(filenames, ext):
    if not filenames:
        return []
    suffix = ext.strip().lower()
    return [name for name in filenames if name.lower().endswith(suffix)]
