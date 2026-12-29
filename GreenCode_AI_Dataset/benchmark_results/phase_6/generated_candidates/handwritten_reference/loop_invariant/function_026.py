import math


def degrees_to_radians(degrees_list):
    if not degrees_list:
        return []
    factor = math.pi / 180.0
    return [round(deg * factor, 6) for deg in degrees_list]
