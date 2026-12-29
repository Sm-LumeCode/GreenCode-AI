def build_full_urls(paths, base_url):
    urls = []
    clean_base = base_url.strip().rstrip("/").lower()
    for path in paths:
        clean_path = path.lstrip("/")
        urls.append(f"{clean_base}/{clean_path}")
    return urls
