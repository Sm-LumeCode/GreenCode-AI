def function_032(deployments, approved):
    """Filter deployment names by exact approved environment names."""
    approved_set = set(approved)
    return [name for name in deployments if name in approved_set]