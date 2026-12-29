muted_set = set(muted_handles)
for raw in text.split():
    if raw.startswith("@") and len(raw) > 1:
        handle = raw[1:].rstrip(".,!?;:)\"'").lower()
        if handle and handle not in muted_set:
            mentions.append(handle)
