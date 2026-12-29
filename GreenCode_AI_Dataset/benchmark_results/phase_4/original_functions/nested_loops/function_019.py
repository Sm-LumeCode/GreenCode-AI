"""NL_019: Merge overlapping or touching maintenance windows.

Contract:
- Inputs: windows (list[tuple[int, int]] as (start, end) with start <= end)
- Output: sorted list[tuple[int, int]] of disjoint merged windows. Touching
  windows (a_end == b_start) ARE merged.
- Edge cases: empty list returns []; single window; identical windows;
  unsorted input; does not mutate input list.
"""


def merge_maintenance_windows(windows):
    if not windows:
        return []
    merged = list(windows)
    changed = True
    while changed:
        changed = False
        next_merged = []
        used = [False] * len(merged)
        for i in range(len(merged)):
            if used[i]:
                continue
            s, e = merged[i]
            used[i] = True
            for j in range(i + 1, len(merged)):
                if used[j]:
                    continue
                os, oe = merged[j]
                if not (oe < s or os > e):
                    s = min(s, os)
                    e = max(e, oe)
                    used[j] = True
                    changed = True
            next_merged.append((s, e))
        merged = next_merged
    merged.sort()
    return merged
