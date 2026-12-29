"""LTS_025: Check whether any sensor code in a stream triggers a critical fault.

Contract:
- Inputs: stream_codes (list[str]), critical_codes (list[str])
- Output: bool (True if any code in stream_codes is in critical_codes).
- Note: Early-exit workloads can regress when building a full set upfront.
"""


def has_critical_fault(stream_codes, critical_codes):
    for code in stream_codes:
        if code in critical_codes:
            return True
    return False
