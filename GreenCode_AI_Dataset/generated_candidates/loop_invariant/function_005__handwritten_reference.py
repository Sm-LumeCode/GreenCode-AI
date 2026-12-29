# Keep sensor readings above the mean.
def above_average(readings):
    """Return the readings that exceed the arithmetic mean."""
    if not isinstance(readings, (list, tuple)):
        readings = list(readings)
    if not readings:
        return []
    mean = sum(readings) / len(readings)
    return [value for value in readings if value > mean]
