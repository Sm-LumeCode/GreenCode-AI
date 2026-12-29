def common_warehouse_skus(warehouse_a, warehouse_b):
    """LTS_017: Return common SKUs present in both warehouse lists in first-list order.

    Contract:
    - Inputs: warehouse_a (list[str]), warehouse_b (list[str])
    - Output: list[str] of SKUs from warehouse_a that also appear in warehouse_b,
      preserving warehouse_a order and duplicates.
    - Edge cases: empty lists, no overlap, duplicates in warehouse_a kept.
    """
    b_set = set(warehouse_b)
    return [sku for sku in warehouse_a if sku in b_set]
