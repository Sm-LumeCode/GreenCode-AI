# Attach customer names to orders.
def join_orders(orders, customers):
    """Pair each order id with its customer's name (None if unknown)."""
    joined = []
    for order in orders:
        name = None
        for customer in customers:
            if customer["id"] == order["customer_id"]:
                name = customer["name"]
                break
        joined.append((order["order_id"], name))
    return joined
