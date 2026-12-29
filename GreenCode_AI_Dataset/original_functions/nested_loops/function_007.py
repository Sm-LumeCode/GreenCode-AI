# Assign each store to its nearest warehouse on a line.
def nearest_warehouses(stores, warehouses):
    """Return the closest warehouse position for each store position."""
    assignments = []
    for store in stores:
        nearest = None
        for warehouse in warehouses:
            if nearest is None or abs(warehouse - store) < abs(nearest - store):
                nearest = warehouse
        assignments.append(nearest)
    return assignments
