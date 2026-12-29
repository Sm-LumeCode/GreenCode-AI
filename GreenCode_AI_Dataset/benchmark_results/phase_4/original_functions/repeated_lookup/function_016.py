"""RL_016: Summarize HTTP status family counts ('1xx'..'5xx', 'other').

Contract:
- Inputs: status_codes (list[int])
- Output: dict[str, int] with fixed keys '1xx', '2xx', '3xx', '4xx', '5xx', 'other'.
- Edge cases: empty list returns all zeros; out-of-range codes count as 'other'.
- Note: Repeated list scans on tiny logs may behave differently from single pass.
"""


def summarize_http_status_families(status_codes):
    return {
        "1xx": sum(1 for c in status_codes if 100 <= c < 200),
        "2xx": sum(1 for c in status_codes if 200 <= c < 300),
        "3xx": sum(1 for c in status_codes if 300 <= c < 400),
        "4xx": sum(1 for c in status_codes if 400 <= c < 500),
        "5xx": sum(1 for c in status_codes if 500 <= c < 600),
        "other": sum(1 for c in status_codes if not (100 <= c < 600)),
    }
