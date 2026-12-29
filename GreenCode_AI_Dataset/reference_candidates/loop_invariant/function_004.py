# Sample the path of a projectile.
import math


def projectile_positions(speed, angle_degrees, times):
    """Return the (x, y) position at each time, ignoring air resistance."""
    if not isinstance(times, (list, tuple)):
        times = list(times)
    if not times:
        return []
    angle = math.radians(angle_degrees)
    vx = speed * math.cos(angle)
    vy = speed * math.sin(angle)
    return [(round(vx * t, 3), round(vy * t - 4.905 * t * t, 3)) for t in times]
