# Total a shopping cart against a price catalog.
def cart_total(cart, catalog):
    """Return the total price in cents of (item, quantity) pairs."""
    total = 0
    for item, quantity in cart:
        matches = [price for name, price in catalog if name == item]
        if not matches:
            raise KeyError(item)
        total += matches[0] * quantity
    return total
