"""LTS_028: Return True if all required config keys exist in a small key list.

Contract:
- Inputs: required_keys (list[str]), present_keys (list[str])
- Output: bool (True if every key in required_keys is in present_keys).
- Note: Early return on first missing key.
"""


def all_keys_present(required_keys, present_keys):
    for key in required_keys:
        if key not in present_keys:
            return False
    return True
