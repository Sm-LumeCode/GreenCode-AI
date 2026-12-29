def sum_quantities_for_skus(items, target_skus):
    totals = {}
    for sku in target_skus:
        if sku not in totals:
            totals[sku] = 0
    for item_sku, qty in items:
        if item_sku in totals:
            totals[item_sku] += qty
    return totals
