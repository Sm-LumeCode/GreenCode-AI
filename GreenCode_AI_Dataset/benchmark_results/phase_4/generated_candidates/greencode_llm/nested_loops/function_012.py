if window_size <= 0:
    raise ValueError("window_size must be positive")
result = []
window_sum = 0
for i, val in enumerate(values):
    window_sum += val
    if i >= window_size:
        window_sum -= values[i - window_size]
    result.append(window_sum)
return result
