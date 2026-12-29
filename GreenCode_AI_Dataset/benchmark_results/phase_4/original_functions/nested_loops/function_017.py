"""NL_017: Find the first duplicate (user_id, ip) session pair.

Contract:
- Inputs: sessions (list[tuple[str, str]])
- Output: tuple[str, str] | None (first repeated (user_id, ip) encountered in
  left-to-right order, or None if all pairs are unique).
- Edge cases: empty list returns None; single session returns None; early dup.
- Note: Early exit on tiny inputs may make hash-set overhead negligible/slower.
"""


def find_first_duplicate_session(sessions):
    n = len(sessions)
    for j in range(n):
        pair = sessions[j]
        for i in range(j):
            if sessions[i] == pair:
                return pair
    return None
