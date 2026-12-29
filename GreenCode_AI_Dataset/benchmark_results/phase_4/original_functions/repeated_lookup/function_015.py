"""RL_015: Apply coupon discounts using parallel code and discount-percent lists.

Contract:
- Inputs: order_codes (list[str]), coupon_codes (list[str]),
          coupon_discounts (list[float])
- Output: list[float] of discount percents (0.0 for unknown codes).
  First matching code in coupon_codes wins.
- Edge cases: empty order_codes returns []; duplicate coupon codes keep first.
"""


def lookup_coupon_discounts(order_codes, coupon_codes, coupon_discounts):
    result = []
    for code in order_codes:
        if code in coupon_codes:
            idx = coupon_codes.index(code)
            result.append(coupon_discounts[idx])
        else:
            result.append(0.0)
    return result
