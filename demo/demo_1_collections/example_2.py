"""Repeatedly search records to retrieve each requested record."""
# Complexity: O(Q*R) original; O(R+Q) average using an ID-to-record dict.
# Memory: optimized lookup adds O(R). Safe when record IDs are unique (or when
# last-record-wins is intended); this input has unique IDs. Output follows the
# request order, including duplicate requests. Missing IDs are ignored.

def find_requested_records():
    records = [{"id": i, "name": f"Learner {i:04d}", "score": i % 101} for i in range(1000)]
    requested_ids = [i for i in range(0, 1000, 3)] + [999, 0]
    found = []
    for requested_id in requested_ids:
        for record in records:  # repeated full scan
            if record["id"] == requested_id:
                found.append(record["name"])
                break
    return found


def main():
    names = find_requested_records()
    print(f"matches={len(names)}, first={names[0]}, last={names[-1]}")


# Expected output: matches=336, first=Learner 0000, last=Learner 0000
if __name__ == "__main__":
    main()
