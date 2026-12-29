"""LTS_013: Filter URLs whose file extension is in a blocked extensions list.

Contract:
- Inputs: urls (list[str]), blocked_extensions (list[str])
- Output: list[str] of allowed URLs in original order (duplicates preserved).
- Extension is taken from the path component before '?' or '#', lowercased,
  including leading dot (e.g. '.exe'). URLs with no dot in the final segment
  are allowed.
- Note: Small blocked_extensions lists may make set conversion neutral/slower.
"""


def filter_urls_by_extension(urls, blocked_extensions):
    allowed = []
    for url in urls:
        path = url.split("?", 1)[0].split("#", 1)[0]
        last = path.rsplit("/", 1)[-1]
        if "." in last:
            ext = "." + last.rsplit(".", 1)[-1].lower()
            if ext in blocked_extensions:
                continue
        allowed.append(url)
    return allowed
