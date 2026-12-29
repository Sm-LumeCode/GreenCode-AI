def function_034(manifests, blocked):
    """Filter package manifests against a list of blocked license identifiers."""
    return [m for m in manifests if m["license"] not in blocked]
