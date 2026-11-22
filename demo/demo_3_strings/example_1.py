"""Build a deterministic report using repeated concatenation."""
# Additional demonstration candidate: str.join() reduces repeated immutable
# string allocations. The current detector/provider do not implement this.
# Complexity: commonly O(total output squared) across repeated concatenation;
# O(total output) with join. Memory: join temporarily holds parts and output.
# Output order is preserved; empty input produces an empty string.

def make_report():
    lines = [f"row={i:04d};status=ready" for i in range(1600)]
    report = ""
    for line in lines:
        report += line + "\n"
    return report


def main():
    report = make_report()
    print(f"lines={report.count(chr(10))}, first={report.splitlines()[0]}, last={report.splitlines()[-1]}")


# Expected output: lines=1600, first=row=0000;status=ready, last=row=1599;status=ready
if __name__ == "__main__":
    main()
