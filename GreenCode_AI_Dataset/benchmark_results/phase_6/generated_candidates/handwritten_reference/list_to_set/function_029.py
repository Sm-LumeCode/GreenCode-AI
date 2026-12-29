def exclude_ignored_items(items, ignore_list):
    ignored = set(ignore_list)
    return [item for item in items if item not in ignored]
