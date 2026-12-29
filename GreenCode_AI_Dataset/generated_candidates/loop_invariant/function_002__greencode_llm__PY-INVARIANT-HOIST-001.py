def convert_prices(prices, rates, currency, tax_rate):
    """Convert each price with rates[currency] and apply tax."""
    converted = []
    rate = rates[currency]
    multiplier = 1 + tax_rate
    for price in prices:
        converted.append(round(price * rate * multiplier, 2))
    return converted