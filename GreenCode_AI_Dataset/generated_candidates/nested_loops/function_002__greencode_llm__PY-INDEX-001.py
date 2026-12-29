customer_index = {}
for customer in customers:
    customer_index.setdefault(customer["id"], customer["name"])
joined = []
for order in orders:
    name = customer_index.get(order["customer_id"])
    joined.append((order["order_id"], name))
return joined