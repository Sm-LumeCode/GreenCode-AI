# Adjust brightness and contrast of a grayscale image.
def adjust_image(pixels, brightness, contrast):
    """Apply contrast then brightness to a 2D grayscale image."""
    output = []
    factor = None
    for row in pixels:
        new_row = []
        for value in row:
            if factor is None:
                factor = (259 * (contrast + 255)) / (255 * (259 - contrast))
            adjusted = factor * (value - 128) + 128 + brightness
            new_row.append(max(0, min(255, int(adjusted))))
        output.append(new_row)
    return output
