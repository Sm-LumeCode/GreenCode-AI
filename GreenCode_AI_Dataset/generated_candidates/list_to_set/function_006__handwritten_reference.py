# Breadth-first traversal of connected rooms.
def reachable_rooms(doors, start):
    """Return rooms reachable from start, in breadth-first visiting order."""
    visited = [start]
    try:
        seen = {start}
        hashable = True
    except TypeError:
        seen = set()
        hashable = False
    position = 0
    while position < len(visited):
        for neighbour in doors.get(visited[position], []):
            if hashable:
                try:
                    if neighbour not in seen:
                        seen.add(neighbour)
                        visited.append(neighbour)
                except TypeError:
                    if neighbour not in visited:
                        visited.append(neighbour)
            else:
                if neighbour not in visited:
                    visited.append(neighbour)
        position += 1
    return visited
