def function_032(deployments, approved):
    """Filter deployment names by exact approved environment names."""
    return [name for name in deployments if name in approved]
