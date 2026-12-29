def format_kv_lines(items, separator):
    if not items:
        return []
    sep = separator.strip() or "="
    return [f"{k}{sep}{v}" for k, v in items]
