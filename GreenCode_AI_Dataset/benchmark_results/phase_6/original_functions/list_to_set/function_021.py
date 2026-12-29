"""LTS_021: Filter HTTP request logs to allowed standard HTTP methods.

Contract:
- Inputs: requests (list[dict] with 'method': str), allowed_methods (list[str])
- Output: list[dict] preserving input order and duplicates.
- Note: Standard HTTP method allowlists are typically tiny (3-6 items).
"""


def filter_http_methods(requests, allowed_methods):
    return [req for req in requests if req["method"] in allowed_methods]
