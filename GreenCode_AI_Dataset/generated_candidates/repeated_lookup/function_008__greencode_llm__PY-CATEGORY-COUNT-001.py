name_to_qty = dict(zip(names, quantities))
for item, wanted in requests:
    available = name_to_qty.get(item, 0)
    if wanted > available:
        shortfalls[item] = wanted - available