"""LTS_023: Filter alert messages matching a small severity-level list.

Contract:
- Inputs: alerts (list[tuple[str, str]] as (level, msg)), target_levels (list[str])
- Output: list[str] of messages whose level is in target_levels, preserving order.
"""


def filter_alerts_by_severity(alerts, target_levels):
    return [msg for level, msg in alerts if level in target_levels]
