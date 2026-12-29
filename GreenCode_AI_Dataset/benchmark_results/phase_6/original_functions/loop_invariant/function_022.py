"""LI_022: Format key-value pairs using a normalized separator string.

Contract:
- Inputs: items (list[tuple[str, str]]), separator (str)
- Output: list[str] of f"{k}{sep}{v}" where sep = separator.strip() or '='.
"""


def format_kv_lines(items, separator):
    lines = []
    for k, v in items:
        sep = separator.strip() or "="
        lines.append(f"{k}{sep}{v}")
    return lines
