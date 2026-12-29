if block_size <= 0:
    raise ValueError("block_size must be positive")
mins = []
for start in range(0, len(values), block_size):
    block = values[start:start + block_size]
    mins.append(min(block))
return mins
