def any_rectangles_overlap(rects):
    if len(rects) < 2:
        return False
    ordered = sorted(rects, key=lambda r: r[0])
    n = len(ordered)
    for i in range(n):
        ax1, ay1, ax2, ay2 = ordered[i]
        for j in range(i + 1, n):
            bx1, by1, bx2, by2 = ordered[j]
            if bx1 >= ax2:
                break
            if ay1 < by2 and by1 < ay2:
                return True
    return False
