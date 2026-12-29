out = []
for i, a in enumerate(rectangles):
    for j in range(i + 1, len(rectangles)):
        b = rectangles[j]
        if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
            out.append((i, j))
return out