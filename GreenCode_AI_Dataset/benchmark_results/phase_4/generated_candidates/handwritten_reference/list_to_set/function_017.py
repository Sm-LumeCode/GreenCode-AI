def common_warehouse_skus(warehouse_a, warehouse_b):
    b_set = set(warehouse_b)
    return [sku for sku in warehouse_a if sku in b_set]
