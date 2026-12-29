def function_032(recipients, preferences, default):
    """Resolve notification channels through recipient preference rows."""
    # Build an index of the first preference per recipient
    index = {}
    for row in preferences:
        recipient = row["recipient"]
        # Only set the first occurrence
        index.setdefault(recipient, row["channel"])
    out = []
    for recipient in recipients:
        # Use the indexed channel if present, otherwise default
        out.append(index.get(recipient, default))
    return out