coupon_map = {code: discount for code, discount in zip(coupon_codes, coupon_discounts)}
for code in order_codes:
    result.append(coupon_map.get(code, 0.0))
