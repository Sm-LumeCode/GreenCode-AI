# Attach customer names to orders.
def join_orders(orders, customers):
    """Pair each order id with its customer's name (None if unknown)."""
    if not isinstance(customers, (list, tuple)):
        customers = list(customers)
    by_id = {}
    unhashable = []
    for customer in customers:
        cid = customer["id"]
        try:
            if cid not in by_id:
                by_id[cid] = customer["name"]
        except TypeError:
            unhashable.append((cid, customer["name"]))
    joined = []
    for order in orders:
        oid = order["order_id"]
        cid = order["customer_id"]
        name = None
        try:
            if cid in by_id:
                name = by_id[cid]
        except TypeError:
            pass
        if name is None and unhashable:
            for u_id, u_name in unhashable:
                if u_id == cid:
                    name = u_name
                    break
        joined.append((oid, name))
    return joined
