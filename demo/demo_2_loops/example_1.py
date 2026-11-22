"""Match event user IDs against a collection of active users."""
# Additional demonstration candidate: detector may flag nested loops, but the
# current provider only generates PY-MEM-001 rewrites, not this join rewrite.
# Complexity: O(E*A) original; O(E+A) average with an active-user set.
# Memory: optimized lookup adds O(A). Safe for hashable IDs; event ordering and
# duplicate events are preserved. Empty inputs produce no matches.

def matching_events():
    active_ids = [f"u{i}" for i in range(900)]
    events = [(f"u{i % 1100}", i) for i in range(2400)]
    matches = []
    for event in events:
        for active_id in active_ids:
            if event[0] == active_id:
                matches.append(event)
                break
    return matches


def main():
    matches = matching_events()
    print(f"matches={len(matches)}, first={matches[0]}, last={matches[-1]}")


# Expected output: matches=2000, first=('u0', 0), last=('u199', 2399)
if __name__ == "__main__":
    main()
