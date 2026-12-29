def extract_active_mentions(text, muted_handles):
    muted = set(muted_handles)
    mentions = []
    for raw in text.split():
        if raw.startswith("@") and len(raw) > 1:
            handle = raw[1:].rstrip(".,!?;:)\"'").lower()
            if handle and handle not in muted:
                mentions.append(handle)
    return mentions
