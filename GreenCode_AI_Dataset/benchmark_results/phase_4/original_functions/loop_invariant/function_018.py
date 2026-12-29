"""LI_018: Rotate 2D points counter-clockwise around the origin by angle_rad.

Contract:
- Inputs: points (list[tuple[float, float]]), angle_rad (float)
- Output: list[tuple[float, float]] rounded to 6 decimal places.
- Edge cases: empty points returns []; angle 0.0 preserves coordinates.
"""
import math


def rotate_points_2d(points, angle_rad):
    rotated = []
    for x, y in points:
        nx = x * math.cos(angle_rad) - y * math.sin(angle_rad)
        ny = x * math.sin(angle_rad) + y * math.cos(angle_rad)
        rotated.append((round(nx, 6), round(ny, 6)))
    return rotated
