def assign_shipment_zones(shipments, zone_table):
    zone_map = {}
    for entry in zone_table:
        sku = entry["sku"]
        if sku not in zone_map:
            zone_map[sku] = entry["zone"]
    return [(item["sku"], item["qty"], zone_map.get(item["sku"], "UNASSIGNED")) for item in shipments]
