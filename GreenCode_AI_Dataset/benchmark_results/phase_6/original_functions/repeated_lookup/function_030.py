"""RL_030: Sum quantities per SKU from a small order list using a linear scan.

Contract:
- Inputs: items (list[tuple[str, int]]), target_skus (list[str])
- Output: dict[str, int] mapping each unique target_sku (first-seen order) to total qty.
"""


def sum_quantities_for_skus(items, target_skus):
    totals = {}
    for sku in target_skus:
        if sku not in totals:
            totals[sku] = sum(qty for item_sku, qty in items if item_sku == sku)
    return totals
