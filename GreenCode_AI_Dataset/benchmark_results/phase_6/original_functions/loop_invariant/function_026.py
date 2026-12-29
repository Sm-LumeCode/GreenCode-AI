"""LI_026: Convert angles from degrees to radians using math.pi / 180.0.

Contract:
- Inputs: degrees_list (list[float])
- Output: list[float] rounded to 6 places.
"""
import math


def degrees_to_radians(degrees_list):
    rads = []
    for deg in degrees_list:
        factor = math.pi / 180.0
        rads.append(round(deg * factor, 6))
    return rads
