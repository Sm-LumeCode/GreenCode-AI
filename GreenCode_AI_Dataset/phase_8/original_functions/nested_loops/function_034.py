def function_034(records):
    """Find byte-record pairs sharing a contiguous three-byte pattern."""
    out = []
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            found = False
            for k in range(max(0, len(records[i]) - 2)):
                if records[i][k:k + 3] in records[j]:
                    found = True
                    break
            if found:
                out.append((i, j))
    return out
