def count_cardinal_moves(moves):
    counts = {"N": 0, "S": 0, "E": 0, "W": 0}
    for m in moves:
        if m in counts:
            counts[m] += 1
    return counts
