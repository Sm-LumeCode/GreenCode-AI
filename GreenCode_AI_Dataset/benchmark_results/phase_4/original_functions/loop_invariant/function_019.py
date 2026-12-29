"""LI_019: Format API endpoint records using merged default and override headers.

Contract (explicit clarification):
- Inputs: endpoints (list[dict] with 'path': str, 'headers': dict[str, str]),
          default_headers (dict[str, str]),
          overrides (dict[str, str])
- Header merging & precedence:
  default_headers (lowest) < overrides (middle) < endpoint['headers'] (highest).
- Duplicate keys: higher-precedence layer completely replaces the value from
  lower-precedence layers. No duplicate keys appear in the formatted output.
- Case sensitivity: header keys are strictly case-sensitive strings
  (e.g. 'Accept' and 'accept' are distinct keys).
- Output: list[str] of f"{path}|{';'.join(f'{k}:{v}' for k, v in sorted(merged.items()))}".
- Edge cases: empty endpoints returns []; empty header dicts produce 'path|'.
"""


def format_endpoint_requests(endpoints, default_headers, overrides):
    formatted = []
    for ep in endpoints:
        merged = dict(default_headers)
        merged.update(overrides)
        merged.update(ep["headers"])
        header_str = ";".join(f"{k}:{v}" for k, v in sorted(merged.items()))
        formatted.append(f"{ep['path']}|{header_str}")
    return formatted
