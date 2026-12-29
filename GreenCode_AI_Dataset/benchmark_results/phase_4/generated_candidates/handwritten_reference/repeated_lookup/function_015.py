def lookup_coupon_discounts(order_codes, coupon_codes, coupon_discounts):
    coupon_map = {}
    for code, disc in zip(coupon_codes, coupon_discounts):
        if code not in coupon_map:
            coupon_map[code] = disc
    return [coupon_map.get(code, 0.0) for code in order_codes]
