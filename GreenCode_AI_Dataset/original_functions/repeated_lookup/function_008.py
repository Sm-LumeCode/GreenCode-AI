# Find stock shortfalls using parallel name and quantity lists.
def stock_shortfalls(requests, names, quantities):
    """Return items whose requested amount exceeds the stock on hand."""
    shortfalls = {}
    for item, wanted in requests:
        available = quantities[names.index(item)] if item in names else 0
        if wanted > available:
            shortfalls[item] = wanted - available
    return shortfalls
