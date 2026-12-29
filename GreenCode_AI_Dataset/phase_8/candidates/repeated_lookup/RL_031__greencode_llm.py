def function_031(lines, catalog):
    """Enrich order lines from a product catalog where duplicate catalog IDs use first entry."""
    # Build an index of catalog items by ID, keeping the first occurrence for duplicates
    index = {}
    for item in catalog:
        index.setdefault(item["id"], item)
    out = []
    for product_id, quantity in lines:
        if product_id in index:
            item = index[product_id]
            out.append((product_id, item["name"], quantity))
    return out