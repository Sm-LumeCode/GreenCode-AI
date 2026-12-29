matched = []
regex = re.compile(pattern)
suffix_tuple = tuple(suffixes)
for name in filenames:
    if regex.search(name) and name.endswith(suffix_tuple):
        matched.append(name)
return matched
