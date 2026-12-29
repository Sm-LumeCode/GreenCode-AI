counts = {
    "N": 0,
    "S": 0,
    "E": 0,
    "W": 0,
}
for move in moves:
    counts[move] += 1
return counts
