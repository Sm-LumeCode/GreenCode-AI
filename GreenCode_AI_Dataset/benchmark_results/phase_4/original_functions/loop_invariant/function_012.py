"""LI_012: Apply a configured tiered discount rate to a list of prices.

Contract:
- Inputs: prices (list[int | float]), config (dict), tier (str)
- Output: list[float] rounded to 2 decimal places.
- Edge cases: empty prices returns [] even if tier is missing from config
  (unguarded hoisting raises KeyError).
- Note: Cheap lookup; gain may be small or neutral on short lists.
"""


def apply_tier_discount(prices, config, tier):
    discounted = []
    for price in prices:
        rate = config["tiers"][tier]["discount"]
        factor = 1.0 - rate
        discounted.append(round(price * factor, 2))
    return discounted
