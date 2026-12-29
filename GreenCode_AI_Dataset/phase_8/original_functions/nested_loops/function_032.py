def function_032(grid):
    """Sum orthogonal neighbors for each cell in a rectangular grid."""
    out = []
    for i, row in enumerate(grid):
        new = []
        for j, _ in enumerate(row):
            total = 0
            for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ni, nj = i + di, j + dj
                if 0 <= ni < len(grid) and 0 <= nj < len(grid[ni]):
                    total += grid[ni][nj]
            new.append(total)
        out.append(new)
    return out
