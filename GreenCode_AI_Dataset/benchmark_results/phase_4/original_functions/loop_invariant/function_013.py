"""LI_013: Build full URLs from relative paths using a normalized base URL.

Contract:
- Inputs: paths (list[str]), base_url (str)
- Output: list[str] with trailing slashes stripped from base_url and leading
  slashes stripped from each path, joined with '/'.
- Edge cases: empty paths returns []; base_url with multiple trailing slashes;
  duplicate paths preserved.
"""


def build_full_urls(paths, base_url):
    urls = []
    for path in paths:
        clean_base = base_url.strip().rstrip("/").lower()
        clean_path = path.lstrip("/")
        urls.append(f"{clean_base}/{clean_path}")
    return urls
