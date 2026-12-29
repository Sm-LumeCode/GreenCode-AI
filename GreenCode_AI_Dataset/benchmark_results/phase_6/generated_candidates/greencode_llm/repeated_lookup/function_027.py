region_map = {rc: rn for rc, rn in regions}
for code in codes:
    out.append(region_map.get(code, "UNKNOWN"))
