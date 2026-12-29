if window_size <= 0:
    raise ValueError("window_size must be positive")
counts = []
window_count = 0
# Use a simple list as a queue to track values in the current window
window = []
for i, val in enumerate(values):
    # Add current value to the window
    window.append(val)
    if val > threshold:
        window_count += 1
    # If window exceeds the desired size, remove the oldest element
    if len(window) > window_size:
        old = window.pop(0)
        if old > threshold:
            window_count -= 1
    counts.append(window_count)
return counts
