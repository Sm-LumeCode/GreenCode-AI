def function_035(objects, tariffs):
    """Compute storage charge by looking up each object class tariff."""
    # Build a tariff lookup dict preserving the first occurrence for duplicate classes
    tariff_lookup = {}
    for tariff_class, rate in tariffs:
        tariff_lookup.setdefault(tariff_class, rate)
    out = []
    for class_name, units in objects:
        rate = tariff_lookup.get(class_name)
        charge = units * rate if rate is not None else 0
        out.append(charge)
    return out