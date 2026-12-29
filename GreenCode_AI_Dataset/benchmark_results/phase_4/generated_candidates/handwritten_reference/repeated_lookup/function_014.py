def resolve_alias_chain(aliases, requests):
    alias_map = {}
    for src, dst in aliases:
        if src not in alias_map:
            alias_map[src] = dst
    resolved = []
    for name in requests:
        current = name
        seen = set()
        while True:
            if current in seen:
                raise ValueError(f"cycle detected at {current}")
            seen.add(current)
            target = alias_map.get(current)
            if target is None:
                resolved.append(current)
                break
            current = target
    return resolved
