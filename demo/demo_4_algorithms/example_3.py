"""Sort a fixed catalog for every query, then search it linearly."""
# Additional demonstration candidate: sort once and use bisect for repeated
# lookups. Current detector/provider do not generate sort/search rewrites.
# Complexity: O(Q*(N log N + N)) original; O(N log N + Q log N) after setup.
# Memory: O(N) for the sorted catalog. Order of query results is preserved;
# missing keys return False. Duplicate catalog values do not change membership.

def find_products():
    catalog = [f"P-{i:05d}" for i in range(1800, 0, -1)]
    queries = [f"P-{i:05d}" for i in range(0, 2000, 2)]
    results = []
    for query in queries:
        ordered_catalog = sorted(catalog)  # repeated sorting
        found = False
        for product in ordered_catalog:
            if product == query:
                found = True
                break
        results.append(found)
    return results


def main():
    results = find_products()
    print(f"queries={len(results)}, found={sum(results)}, first={results[0]}, last={results[-1]}")


# Expected output: queries=1000, found=900, first=False, last=False
if __name__ == "__main__":
    main()
