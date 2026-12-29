def function_035(filenames, mappings, default):
    """Resolve MIME type by the longest matching filename suffix."""
    out = []
    for filename in filenames:
        match, length = default, -1
        for suffix, mime in mappings:
            if filename.endswith(suffix) and len(suffix) > length:
                match, length = mime, len(suffix)
        out.append(match)
    return out
