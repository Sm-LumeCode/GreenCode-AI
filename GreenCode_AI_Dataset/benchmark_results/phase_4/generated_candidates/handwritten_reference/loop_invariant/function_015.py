import re


def filter_matching_filenames(filenames, pattern, suffixes):
    if not filenames:
        return []
    compiled = re.compile(pattern)
    suffix_tuple = tuple(suffixes)
    return [name for name in filenames if compiled.search(name) and name.endswith(suffix_tuple)]
