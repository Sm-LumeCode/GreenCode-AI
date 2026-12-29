"""NL_022: Find the first element from list_a that also appears in list_b.

Contract:
- Inputs: list_a (list[int | str]), list_b (list[int | str])
- Output: matching element from list_a, or None if disjoint.
- Note: Early exit may make building a full set from list_b slower.
"""


def first_shared_element(list_a, list_b):
    for a in list_a:
        for b in list_b:
            if a == b:
                return a
    return None
