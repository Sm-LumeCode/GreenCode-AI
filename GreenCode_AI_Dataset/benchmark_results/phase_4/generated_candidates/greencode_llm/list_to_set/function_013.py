blocked_set = set(blocked_extensions)
allowed = []
for url in urls:
    path = url.split("?", 1)[0].split("#", 1)[0]
    last = path.rsplit("/", 1)[-1]
    if "." in last:
        ext = "." + last.rsplit(".", 1)[-1].lower()
        if ext in blocked_set:
            continue
    allowed.append(url)
return allowed
