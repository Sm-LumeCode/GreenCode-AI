def format_endpoint_requests(endpoints, default_headers, overrides):
    if not endpoints:
        return []
    base = dict(default_headers)
    base.update(overrides)
    formatted = []
    for ep in endpoints:
        merged = dict(base)
        merged.update(ep["headers"])
        header_str = ";".join(f"{k}:{v}" for k, v in sorted(merged.items()))
        formatted.append(f"{ep['path']}|{header_str}")
    return formatted
