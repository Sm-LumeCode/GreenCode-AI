def add_flat_tax(amounts, tax_cfg):
    if not amounts:
        return []
    mult = 1.0 + tax_cfg["rate"]
    return [round(amt * mult, 2) for amt in amounts]
