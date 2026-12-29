def function_034(manifests, blocked):
    """Filter package manifests against a list of blocked license identifiers."""
    blocked_set = set(blocked)
    return [m for m in manifests if m["license"] not in blocked_set]