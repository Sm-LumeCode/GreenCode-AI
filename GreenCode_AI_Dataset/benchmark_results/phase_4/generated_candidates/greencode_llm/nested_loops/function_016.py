zone_map = {}
for entry in zone_table:
    zone_map.setdefault(entry["sku"], entry["zone"])
assigned = []
for item in shipments:
    sku = item["sku"]
    zone = zone_map.get(sku, "UNASSIGNED")
    assigned.append((sku, item["qty"], zone))
return assigned
