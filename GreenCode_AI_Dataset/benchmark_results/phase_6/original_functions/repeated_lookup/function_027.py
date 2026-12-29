"""RL_027: Lookup region names from a small list of (code, name) pairs.

Contract:
- Inputs: codes (list[str]), regions (list[tuple[str, str]])
- Output: list[str] ('UNKNOWN' fallback; first matching code wins).
"""


def resolve_region_names(codes, regions):
    out = []
    for code in codes:
        name = "UNKNOWN"
        for rc, rn in regions:
            if rc == code:
                name = rn
                break
        out.append(name)
    return out
