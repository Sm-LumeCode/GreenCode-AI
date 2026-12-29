# Convert prices to another currency and add tax.
def convert_prices(prices, rates, currency, tax_rate):
    """Convert each price with rates[currency] and apply tax."""
    if not isinstance(prices, (list, tuple)):
        prices = list(prices)
    if not prices:
        return []
    rate = rates[currency]
    multiplier = 1 + tax_rate
    return [round(price * rate * multiplier, 2) for price in prices]
