def format_kv_lines(items, separator):
    lines = []
    sep = separator.strip() or "="
    for k, v in items:
        lines.append(f"{k}{sep}{v}")
    return lines
