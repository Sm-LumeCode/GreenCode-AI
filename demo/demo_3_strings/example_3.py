"""Find log rows with one of several fixed prefixes using repeated startswith."""
# Additional demonstration candidate: combine prefixes into a trie or apply a
# suitable shared-prefix strategy. General prefix sets need care; current
# detector/provider do not generate this. Complexity: O(N*P*L) worst-case;
# trie construction/search is O(total prefix chars + N*L). Memory: O(total
# prefix chars). Row order and duplicates remain preserved; empty input works.

def matching_logs():
    prefixes = ("ERROR:", "WARN:", "FATAL:", "TRACE:")
    rows = [f"{('INFO:' if i % 5 == 0 else prefixes[i % len(prefixes)])} event-{i:05d}" for i in range(6000)]
    matched = []
    for row in rows:
        if row.startswith("ERROR:") or row.startswith("WARN:") or row.startswith("FATAL:") or row.startswith("TRACE:"):
            matched.append(row)
    return matched


def main():
    rows = matching_logs()
    print(f"matched={len(rows)}, first={rows[0]}, last={rows[-1]}")


# Expected output: matched=4800, first=WARN: event-00001, last=TRACE: event-05999
if __name__ == "__main__":
    main()
