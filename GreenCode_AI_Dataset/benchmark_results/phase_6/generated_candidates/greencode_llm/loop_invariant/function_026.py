import math

def degrees_to_radians(degrees_list):
    rads = []
    factor = math.pi / 180.0
    for deg in degrees_list:
        rads.append(round(deg * factor, 6))
    return rads
