"""
Sample module with computational bottleneck for GreenCode AI demonstration
"""

def compute_totals(items):
    """Computes running totals of items with an intentional repeated len() computation bottleneck."""
    total = 0
    # Inefficient: repeated len(items) call inside loop condition and iteration
    n = len(items)
    for i in range(n):
        total += items[i] * 2
    return total


def process_large_dataset():
    """Generates a dataset and runs calculation."""
    data = list(range(100000))
    return compute_totals(data)


if __name__ == "__main__":
    res = process_large_dataset()
    print(f"Result: {res}")