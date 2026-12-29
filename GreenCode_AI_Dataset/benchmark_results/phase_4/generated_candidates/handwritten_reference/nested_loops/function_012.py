def sliding_window_sums(values, window_size):
    if window_size <= 0:
        raise ValueError("window_size must be positive")
    result = []
    running = 0
    for i, val in enumerate(values):
        running += val
        if i >= window_size:
            running -= values[i - window_size]
        result.append(running)
    return result
