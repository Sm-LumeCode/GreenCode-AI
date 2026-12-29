def function_033(keys):
    """Find later duplicate idempotency keys, ignoring None."""
    seen, duplicates = set(), []
    for i, key in enumerate(keys):
        if key is not None and key in seen:
            duplicates.append(i)
        elif key is not None:
            seen.add(key)
    return duplicates
