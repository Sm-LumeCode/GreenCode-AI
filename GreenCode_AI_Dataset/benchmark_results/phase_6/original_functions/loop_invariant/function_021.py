"""LI_021: Apply a flat tax multiplier from a config dict to item prices.

Contract:
- Inputs: amounts (list[float]), tax_cfg (dict with 'rate': float)
- Output: list[float] rounded to 2 decimal places; [] returns [] without reading tax_cfg.
- Note: Very cheap arithmetic invariant; hoisting may be neutral on short lists.
"""


def add_flat_tax(amounts, tax_cfg):
    out = []
    for amt in amounts:
        mult = 1.0 + tax_cfg["rate"]
        out.append(round(amt * mult, 2))
    return out
