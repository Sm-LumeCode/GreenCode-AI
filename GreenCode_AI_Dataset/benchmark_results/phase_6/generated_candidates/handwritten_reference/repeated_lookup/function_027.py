def resolve_region_names(codes, regions):
    region_map = {}
    for rc, rn in regions:
        if rc not in region_map:
            region_map[rc] = rn
    return [region_map.get(code, "UNKNOWN") for code in codes]
