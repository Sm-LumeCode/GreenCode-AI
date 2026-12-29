"""NL_015: Check whether any two axis-aligned rectangles strictly overlap.

Contract:
- Inputs: rects (list[tuple[int, int, int, int]] as (x1, y1, x2, y2) with x1 < x2, y1 < y2)
- Output: bool (True if any pair shares positive intersection area; touching
  edges or corners do NOT count as overlap).
- Edge cases: fewer than 2 rects returns False; identical rects overlap.
- Note: Sweep-line sorting overhead may slow down small rect lists.
"""


def any_rectangles_overlap(rects):
    n = len(rects)
    for i in range(n):
        ax1, ay1, ax2, ay2 = rects[i]
        for j in range(i + 1, n):
            bx1, by1, bx2, by2 = rects[j]
            if ax1 < bx2 and bx1 < ax2 and ay1 < by2 and by1 < ay2:
                return True
    return False
