# Split scanned product codes into known and unknown.
def partition_scans(scans, catalog):
    """Split scanned SKUs by whether they appear in the catalog. Consumes scans once."""
    if isinstance(catalog, str):
        cat = catalog
    else:
        try:
            cat = set(catalog)
        except TypeError:
            cat = catalog
    known, unknown = [], []
    for sku in scans:
        try:
            in_cat = sku in cat
        except TypeError:
            in_cat = sku in catalog
        if in_cat:
            known.append(sku)
        else:
            unknown.append(sku)
    return known, unknown
