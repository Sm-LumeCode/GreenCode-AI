def block_minimums(values, block_size):
    if block_size <= 0:
        raise ValueError("block_size must be positive")
    return [min(values[i:i + block_size]) for i in range(0, len(values), block_size)]
