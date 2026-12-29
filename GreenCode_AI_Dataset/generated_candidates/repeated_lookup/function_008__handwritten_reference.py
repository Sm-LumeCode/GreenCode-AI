# Find stock shortfalls using parallel name and quantity lists.
def stock_shortfalls(requests, names, quantities):
    """Return items whose requested amount exceeds the stock on hand."""
    stock = {}
    for name, qty in zip(names, quantities):
        try:
            if name not in stock:
                stock[name] = qty
        except TypeError:
            stock = None
            break
    if stock is None:
        shortfalls = {}
        for item, wanted in requests:
            available = quantities[names.index(item)] if item in names else 0
            if wanted > available:
                shortfalls[item] = wanted - available
        return shortfalls
    shortfalls = {}
    for item, wanted in requests:
        try:
            available = stock.get(item, 0)
        except TypeError:
            available = quantities[names.index(item)] if item in names else 0
        if wanted > available:
            shortfalls[item] = wanted - available
    return shortfalls
