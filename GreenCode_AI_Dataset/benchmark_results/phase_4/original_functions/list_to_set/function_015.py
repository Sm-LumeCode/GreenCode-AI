"""LTS_015: Detect the first circular dependency encountered during DFS walk.

Contract:
- Inputs: graph (dict[str, list[str]]), start (str)
- Output: tuple (cycle_node, True) for the first back-edge target found,
  or (None, False) if acyclic or start not in graph.
- Uses deterministic DFS following neighbor order.
- Note: Early exit / shallow recursion may make companion set neutral or slower.
"""


def find_first_dependency_cycle(graph, start):
    if start not in graph:
        return None, False
    visited = []
    stack = [(start, iter(graph[start]))]
    active = [start]
    while stack:
        node, it = stack[-1]
        try:
            nxt = next(it)
            if nxt in active:
                return nxt, True
            if nxt not in visited:
                stack.append((nxt, iter(graph.get(nxt, []))))
                active.append(nxt)
        except StopIteration:
            stack.pop()
            active.pop()
            visited.append(node)
    return None, False
