from collections import Counter


def are_permutations(first, second):
    if len(first) != len(second):
        return False
    return Counter(first) == Counter(second)
