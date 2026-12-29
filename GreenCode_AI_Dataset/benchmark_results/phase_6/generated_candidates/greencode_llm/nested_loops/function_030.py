xs = sorted(p[0] for p in points)
ys = sorted(p[1] for p in points)
n = len(points)
# prefix sums for x and y
pref_x = [0]
for x in xs:
    pref_x.append(pref_x[-1] + x)
pref_y = [0]
for y in ys:
    pref_y.append(pref_y[-1] + y)
total = 0
for i, x in enumerate(xs):
    # distance contribution of x with all points after i
    total += x * (n - i - 1) - (pref_x[-1] - pref_x[i + 1])
for i, y in enumerate(ys):
    total += y * (n - i - 1) - (pref_y[-1] - pref_y[i + 1])
return total
