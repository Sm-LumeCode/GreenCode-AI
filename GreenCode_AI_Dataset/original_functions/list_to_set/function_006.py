# Breadth-first traversal of connected rooms.
def reachable_rooms(doors, start):
    """Return rooms reachable from start, in breadth-first visiting order."""
    visited = [start]
    position = 0
    while position < len(visited):
        for neighbour in doors.get(visited[position], []):
            if neighbour not in visited:
                visited.append(neighbour)
        position += 1
    return visited
