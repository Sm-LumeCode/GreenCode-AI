# Sort warehouses once for efficient binary search
sorted_warehouses = sorted(warehouses)
assignments = []
for store in stores:
    # Find insertion point
    idx = bisect.bisect_left(sorted_warehouses, store)
    # Candidates: left and right neighbor
    left = sorted_warehouses[idx - 1] if idx > 0 else None
    right = sorted_warehouses[idx] if idx < len(sorted_warehouses) else None
    # Determine nearest
    if left is None:
        nearest = right
    elif right is None:
        nearest = left
    else:
        nearest = left if abs(left - store) <= abs(right - store) else right
    assignments.append(nearest)
return assignments