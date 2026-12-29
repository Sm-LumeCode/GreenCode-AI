"""NL_016: Join shipment items with a warehouse zone lookup table.

Contract:
- Inputs: shipments (list[dict] with 'sku', 'qty'),
          zone_table (list[dict] with 'sku', 'zone')
- Output: list[tuple[str, int, str]] of (sku, qty, zone) where unmatched SKUs
  receive 'UNASSIGNED'. First matching entry in zone_table wins.
- Edge cases: empty shipments returns []; duplicate SKUs in zone_table keep first.
"""


def assign_shipment_zones(shipments, zone_table):
    assigned = []
    for item in shipments:
        sku = item["sku"]
        zone = "UNASSIGNED"
        for entry in zone_table:
            if entry["sku"] == sku:
                zone = entry["zone"]
                break
        assigned.append((sku, item["qty"], zone))
    return assigned
