def function_032(locales, fallbacks, templates):
    """Resolve message templates through ordered locale fallback chains."""
    out = []
    for locale in locales:
        found = None
        for candidate in [locale] + fallbacks.get(locale, []):
            if candidate in templates:
                found = templates[candidate]
                break
        out.append(found)
    return out
