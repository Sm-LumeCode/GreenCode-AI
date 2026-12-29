"""LI_016: Filter ISO date-time strings strictly after a cutoff timestamp.

Contract:
- Inputs: timestamps (list[str] ISO-8601), cutoff_iso (str ISO-8601)
- Output: list[str] of timestamps strictly after cutoff_iso, preserving order.
- Edge cases: empty timestamps returns [] without parsing cutoff_iso;
  equal timestamp is excluded.
"""
from datetime import datetime


def filter_timestamps_after(timestamps, cutoff_iso):
    kept = []
    for ts in timestamps:
        if datetime.fromisoformat(ts) > datetime.fromisoformat(cutoff_iso):
            kept.append(ts)
    return kept
