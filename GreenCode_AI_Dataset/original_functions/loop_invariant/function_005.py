# Keep sensor readings above the mean.
def above_average(readings):
    """Return the readings that exceed the arithmetic mean."""
    return [value for value in readings if value > sum(readings) / len(readings)]
