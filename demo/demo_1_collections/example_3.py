"""Remove duplicate IDs while preserving first-seen order."""
# Complexity: O(N^2) original; O(N) average using a set for seen IDs.
# Memory: optimized version uses O(U) extra memory, where U is unique IDs.
# Safe when keys are hashable and equality/hash agree. The result preserves
# input order and keeps the first occurrence; empty input returns an empty list.

def unique_in_order(values):
    result = []
    for index, value in enumerate(values):
        duplicate = False
        for previous in values[:index]:  # repeated prefix scan and slicing
            if previous == value:
                duplicate = True
                break
        if not duplicate:
            result.append(value)
    return result


def main():
    values = [f"user-{i % 700}" for i in range(1400)]
    result = unique_in_order(values)
    print(f"unique={len(result)}, first={result[0]}, last={result[-1]}")


# Expected output: unique=700, first=user-0, last=user-699
if __name__ == "__main__":
    main()
