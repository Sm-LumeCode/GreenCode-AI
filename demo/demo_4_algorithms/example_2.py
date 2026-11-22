"""Find every duplicate transaction ID using repeated prefix scans."""
# Additional demonstration candidate: a set can identify repeats in one pass;
# current detector/provider do not optimize equality-based nested scans.
# Complexity: O(N^2) original; O(N) average with a seen set.
# Memory: O(U) extra. Preserves order of first duplicate appearances and
# reports each duplicate value once. Hashable IDs required for set approach.

def duplicate_ids(values):
    duplicates = []
    for index, value in enumerate(values):
        if value in values[:index] and value not in duplicates:
            duplicates.append(value)
    return duplicates


def main():
    transaction_ids = [f"TX-{i % 900:04d}" for i in range(1800)]
    duplicates = duplicate_ids(transaction_ids)
    print(f"duplicate_ids={len(duplicates)}, first={duplicates[0]}, last={duplicates[-1]}")


# Expected output: duplicate_ids=900, first=TX-0000, last=TX-0899
if __name__ == "__main__":
    main()
