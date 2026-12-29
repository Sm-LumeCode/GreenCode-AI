def format_padded_ids(ids, prefix, width):
    if not ids:
        return []
    tag = prefix.strip().upper()
    return [f"{tag}-{item_id:0{width}d}" for item_id in ids]
