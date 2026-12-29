import math


def rotate_points_2d(points, angle_rad):
    if not points:
        return []
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    return [(round(x * cos_a - y * sin_a, 6), round(x * sin_a + y * cos_a, 6)) for x, y in points]
