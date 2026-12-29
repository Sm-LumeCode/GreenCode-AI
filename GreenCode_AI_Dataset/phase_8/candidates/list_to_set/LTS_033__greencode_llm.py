def function_033(requests, allowed):
    """Keep access requests matching allowed (principal, resource, action) triples."""
    allowed_set = set(allowed)
    return [r for r in requests if (r["principal"], r["resource"], r["action"]) in allowed_set]