def above_average(readings):
    """Return the readings that exceed the arithmetic mean."""
    mean = sum(readings) / len(readings)
    return [value for value in readings if value > mean]