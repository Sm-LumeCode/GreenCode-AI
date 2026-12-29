def count_mutual_follows(edges, pairs):
    # Build a mapping from follower to the set of users they follow
    follower_map = {}
    for src, dst in edges:
        follower_map.setdefault(src, set()).add(dst)

    counts = []
    for user_a, user_b in pairs:
        follows_a = follower_map.get(user_a, set())
        follows_b = follower_map.get(user_b, set())
        counts.append(len(follows_a & follows_b))
    return counts
