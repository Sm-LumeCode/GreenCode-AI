inv = 0
n = len(values)
for i in range(n):
    vi = values[i]
    for j in range(i + 1, n):
        if vi > values[j]:
            inv += 1
return inv
