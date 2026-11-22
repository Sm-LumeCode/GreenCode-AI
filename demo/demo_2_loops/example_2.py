"""Recompute the same shipping surcharge for every order."""
# Additional demonstration candidate. The current extension provider does not
# reliably hoist arbitrary invariant expressions; this is a future pattern.
# Complexity: O(O*K) original; O(K+O) by computing the rate once.
# Memory: O(1) either way. Safe because rate and tax are constants for this run;
# outputs retain order. Empty order lists return an empty list.

def invoice_totals():
    orders = [((i % 80) + 20) * 1.0 for i in range(1200)]
    totals = []
    for amount in orders:
        surcharge_rate = sum((part * 0.0001) for part in range(1, 501))
        tax_rate = 0.0825
        totals.append(round(amount * (1 + surcharge_rate + tax_rate), 2))
    return totals





def main():
    totals = invoice_totals()
    print(f"orders={len(totals)}, first={totals[0]:.2f}, last={totals[-1]:.2f}")


# Expected output: orders=1200, first=272.15, last=1347.14
if __name__ == "__main__":
    main()
