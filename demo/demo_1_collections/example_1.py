"""Repeated list membership checks against a stable candidate list."""
# Complexity: O(C*I) original; O(C+I) average with one set build.
# Memory: optimized version adds O(I). Safe only when candidates stay unchanged
# and elements are hashable with ordinary stable equality. Duplicate candidates
# and input order do not affect the returned accepted-item order.

def filter_known_items():
    candidates = [f"item-{i}" for i in range(1200)] + ["item-17", "item-42"]
    incoming = [f"item-{i}" for i in range(1500)] + ["unknown"]
    accepted = []
    for item in incoming:
        if item in candidates:  # repeated linear list scan
            accepted.append(item)
    return accepted


def main():
    accepted = filter_known_items()
    print(f"accepted={len(accepted)}, first={accepted[0]}, last={accepted[-1]}")


# Expected output: accepted=1200, first=item-0, last=item-1199
if __name__ == "__main__":
    main()
