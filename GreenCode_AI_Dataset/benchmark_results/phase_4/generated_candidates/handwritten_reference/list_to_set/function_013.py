def filter_urls_by_extension(urls, blocked_extensions):
    blocked = set(blocked_extensions)
    allowed = []
    for url in urls:
        path = url.split("?", 1)[0].split("#", 1)[0]
        last = path.rsplit("/", 1)[-1]
        if "." in last:
            ext = "." + last.rsplit(".", 1)[-1].lower()
            if ext in blocked:
                continue
        allowed.append(url)
    return allowed
