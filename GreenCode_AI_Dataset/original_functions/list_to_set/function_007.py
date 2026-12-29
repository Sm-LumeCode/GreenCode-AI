# Split scanned product codes into known and unknown.
def partition_scans(scans, catalog):
    """Split scanned SKUs by whether they appear in the catalog. Consumes scans once."""
    known, unknown = [], []
    for sku in scans:
        if sku in catalog:
            known.append(sku)
        else:
            unknown.append(sku)
    return known, unknown
