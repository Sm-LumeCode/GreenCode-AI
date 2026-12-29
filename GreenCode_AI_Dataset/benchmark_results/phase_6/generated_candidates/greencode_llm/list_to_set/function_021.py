def filter_http_methods(requests, allowed_methods):
    allowed_set = set(allowed_methods)
    return [req for req in requests if req["method"] in allowed_set]
