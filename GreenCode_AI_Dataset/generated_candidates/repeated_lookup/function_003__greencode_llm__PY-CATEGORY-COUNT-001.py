def cart_total(cart, catalog):
    """Return the total price in cents of (item, quantity) pairs."""
    # Build an ordered mapping from item name to price.
    price_map = {name: price for name, price in catalog}
    total = 0
    for item, quantity in cart:
        if item not in price_map:
            raise KeyError(item)
        total += price_map[item] * quantity
    return total