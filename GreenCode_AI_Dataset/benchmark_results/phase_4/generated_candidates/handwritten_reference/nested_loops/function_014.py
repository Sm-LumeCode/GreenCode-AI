def count_window_above_threshold(values, window_size, threshold):
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    counts = []
    running = 0
    for i, val in enumerate(values):
        if val > threshold:
            running += 1
        if i >= window_size and values[i - window_size] > threshold:
            running -= 1
        counts.append(running)
    return counts
