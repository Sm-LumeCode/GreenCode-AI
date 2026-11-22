"""Normalize each email against a fixed domain rule repeatedly."""
# Additional demonstration candidate: precompute the normalized domain/prefix
# once. Current detector/provider do not support this transformation.
# Complexity: O(N*D) normalization work; O(N+D) with the rule prepared once.
# Memory: O(1) extra (aside from output). Safe because rule is constant;
# original row order and duplicates are preserved. Empty input gives zero.

def count_company_addresses():
    addresses = [f"Person{i}@Example.COM" if i % 2 == 0 else f"Person{i}@other.net" for i in range(5000)]
    count = 0
    for address in addresses:
        normalized_domain = "@example.com".lower()
        if address.lower().endswith(normalized_domain):
            count += 1
    return count


def main():
    print(f"company_addresses={count_company_addresses()}")


# Expected output: company_addresses=2500
if __name__ == "__main__":
    main()
