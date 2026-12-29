# Sample the path of a projectile.
import math


def projectile_positions(speed, angle_degrees, times):
    """Return the (x, y) position at each time, ignoring air resistance."""
    positions = []
    for t in times:
        angle = math.radians(angle_degrees)
        vx = speed * math.cos(angle)
        vy = speed * math.sin(angle)
        positions.append((round(vx * t, 3), round(vy * t - 4.905 * t * t, 3)))
    return positions
