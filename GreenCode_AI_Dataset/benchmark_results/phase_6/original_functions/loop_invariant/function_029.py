"""LI_029: Compute percentage of a fixed target quota for each measurement.

Contract:
- Inputs: counts (list[int]), quota_cfg (dict with 'target': int)
- Output: list[float] rounded to 2 places; [] returns [].
"""


def quota_percentages(counts, quota_cfg):
    pcts = []
    for c in counts:
        target = quota_cfg["target"]
        pcts.append(round((c / target) * 100.0, 2))
    return pcts
