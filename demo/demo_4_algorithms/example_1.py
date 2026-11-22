"""Repeatedly test product codes against a large list of valid codes."""
# Compatible with the implemented PY-MEM-001 rule when GreenCode analyzes
# is_valid_code(): a stable local list, membership in a loop, no mutation.
# Complexity: O(Q*C) original; O(C+Q) average with a set.
# Memory: O(C) extra. Hashable string IDs are safe; duplicates and matching
# output order are unchanged. Empty queries return zero.

def is_valid_code(code):
    valid_codes = [f"SKU-{i:05d}" for i in range(5000)]
    for _ in range(1):
        if code in valid_codes:
            return True
    return False


def count_valid_orders():
    orders = [f"SKU-{i % 6200:05d}" for i in range(3000)]
    valid_codes = [f"SKU-{i:05d}" for i in range(5000)]
    count = 0
    for code in orders:
        if code in valid_codes:
            count += 1
    return count


def main():
    print(f"valid_orders={count_valid_orders()}, sku_42={is_valid_code('SKU-00042')}")


# Expected output: valid_orders=3000, sku_42=True
if __name__ == "__main__":
    main()
