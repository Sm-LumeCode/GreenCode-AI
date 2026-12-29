import re


def count_regex_matches(lines, pattern):
    if not lines:
        return 0
    compiled = re.compile(pattern)
    return sum(1 for line in lines if compiled.search(line))
