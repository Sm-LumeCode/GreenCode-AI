# Split scanned product codes into known and unknown.
def partition_scans(scans, catalog):
    """Split scanned SKUs by whether they appear in the catalog. Consumes scans once."""
    known, unknown = [], []
    catalog_set = set(catalog)
    for sku in scans:
        if sku in catalog_set:
            known.append(sku)
        else:
            unknown.append(sku)
    return known, unknown
