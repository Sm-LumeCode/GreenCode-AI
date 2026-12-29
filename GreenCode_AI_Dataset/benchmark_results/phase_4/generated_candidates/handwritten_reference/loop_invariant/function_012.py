def apply_tier_discount(prices, config, tier):
    if not prices:
        return []
    rate = config["tiers"][tier]["discount"]
    factor = 1.0 - rate
    return [round(price * factor, 2) for price in prices]
