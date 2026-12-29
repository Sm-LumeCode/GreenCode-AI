visited = [start]
visited_set = {start}
position = 0
while position < len(visited):
    for neighbour in doors.get(visited[position], []):
        if neighbour not in visited_set:
            visited.append(neighbour)
            visited_set.add(neighbour)
    position += 1
return visited