# Total a shopping cart against a price catalog.
def cart_total(cart, catalog):
    """Return the total price in cents of (item, quantity) pairs."""
    if not isinstance(cart, (list, tuple)):
        cart = list(cart)
    if not cart:
        return 0
    prices = {}
    unhashable = []
    for name, price in catalog:
        try:
            if name not in prices:
                prices[name] = price
        except TypeError:
            unhashable.append((name, price))
    total = 0
    for item, quantity in cart:
        price = None
        found = False
        try:
            if item in prices:
                price = prices[item]
                found = True
        except TypeError:
            pass
        if not found:
            for u_name, u_price in unhashable:
                if u_name == item:
                    price = u_price
                    found = True
                    break
        if not found:
            raise KeyError(item)
        total += price * quantity
    return total
