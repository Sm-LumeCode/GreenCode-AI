def apply_tier_discount(prices, config, tier):
    discounted = []
    rate = config["tiers"][tier]["discount"]
    factor = 1.0 - rate
    for price in prices:
        discounted.append(round(price * factor, 2))
    return discounted
