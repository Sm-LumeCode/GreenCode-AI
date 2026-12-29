"""RL_020: Compute mutual follower count for each requested user pair.

Contract:
- Inputs: edges (list[tuple[str, str]] as (follower, followed)),
          pairs (list[tuple[str, str]] as (user_a, user_b))
- Output: list[int] where entry i is the number of distinct users followed by
  BOTH user_a and user_b.
- Edge cases: empty pairs returns []; empty edges yields all 0s; duplicate
  edges counted only once; unknown users have 0 mutual follows.
"""


def count_mutual_follows(edges, pairs):
    counts = []
    for user_a, user_b in pairs:
        follows_a = set()
        for src, dst in edges:
            if src == user_a:
                follows_a.add(dst)
        follows_b = set()
        for src, dst in edges:
            if src == user_b:
                follows_b.add(dst)
        counts.append(len(follows_a & follows_b))
    return counts
