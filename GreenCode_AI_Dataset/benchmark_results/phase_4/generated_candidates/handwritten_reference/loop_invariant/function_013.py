def build_full_urls(paths, base_url):
    if not paths:
        return []
    clean_base = base_url.strip().rstrip("/").lower()
    return [f"{clean_base}/{path.lstrip('/')}" for path in paths]
