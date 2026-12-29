totals = {sku: 0 for sku in target_skus}
for item_sku, qty in items:
    if item_sku in totals:
        totals[item_sku] += qty
return totals
