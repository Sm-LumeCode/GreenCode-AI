# Convert prices to another currency and add tax.
def convert_prices(prices, rates, currency, tax_rate):
    """Convert each price with rates[currency] and apply tax."""
    converted = []
    for price in prices:
        rate = rates[currency]
        multiplier = 1 + tax_rate
        converted.append(round(price * rate * multiplier, 2))
    return converted
