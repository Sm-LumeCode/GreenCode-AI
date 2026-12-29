def find_first_dependency_cycle(graph, start):
    if start not in graph:
        return None, False
    visited = set()
    stack = [(start, iter(graph[start]))]
    active = {start}
    while stack:
        node, it = stack[-1]
        try:
            nxt = next(it)
            if nxt in active:
                return nxt, True
            if nxt not in visited:
                stack.append((nxt, iter(graph.get(nxt, []))))
                active.add(nxt)
        except StopIteration:
            stack.pop()
            active.remove(node)
            visited.add(node)
    return None, False
