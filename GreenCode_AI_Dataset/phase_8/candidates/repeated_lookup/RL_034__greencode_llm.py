def function_034(event_codes, templates):
    """Map event codes to the first matching localized message template."""
    # Build an index of the first template for each code
    index = {}
    for template_code, template in templates:
        index.setdefault(template_code, template)
    out = []
    for code in event_codes:
        out.append(index.get(code))
    return out