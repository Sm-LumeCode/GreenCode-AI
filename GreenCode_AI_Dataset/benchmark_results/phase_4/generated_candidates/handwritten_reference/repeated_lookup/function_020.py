def count_mutual_follows(edges, pairs):
    if not pairs:
        return []
    adj = {}
    for src, dst in edges:
        s = adj.get(src)
        if s is None:
            adj[src] = {dst}
        else:
            s.add(dst)
    empty = set()
    return [len(adj.get(a, empty) & adj.get(b, empty)) for a, b in pairs]
