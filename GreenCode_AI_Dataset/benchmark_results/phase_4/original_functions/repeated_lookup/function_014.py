"""RL_014: Resolve chained alias redirects with explicit cycle detection.

Contract (explicit clarification):
- Inputs: aliases (list[tuple[str, str]] as (source, target)),
          requests (list[str])
- Duplicate alias sources: first occurrence of source in aliases wins.
- Missing alias (termination): if the current name has no outgoing alias pair,
  resolution terminates normally and returns that current name.
- Cycle handling: if following hops revisits any name already visited in the
  current request's chain (including self-loops like ('a', 'a')), resolution
  terminates immediately by raising ValueError(f"cycle detected at {current}").
- Output: list[str] of resolved terminal names in request order.
- Edge cases: empty requests returns []; empty aliases returns copy of requests.
- Note: Short alias chains may make dict pre-indexing neutral or slower.
"""


def resolve_alias_chain(aliases, requests):
    resolved = []
    for name in requests:
        current = name
        seen = set()
        while True:
            if current in seen:
                raise ValueError(f"cycle detected at {current}")
            seen.add(current)
            target = None
            for src, dst in aliases:
                if src == current:
                    target = dst
                    break
            if target is None:
                resolved.append(current)
                break
            current = target
    return resolved
