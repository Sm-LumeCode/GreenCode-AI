# Edit a tag list in place: remove some tags and add new ones.
def update_tags(tags, removals, additions):
    """Remove tags listed in removals, then append unseen additions. Mutates tags.

    Existing duplicates that are not removed are kept.
    """
    if isinstance(removals, str):
        rem = removals
    else:
        try:
            rem = set(removals)
        except TypeError:
            rem = removals
    try:
        kept = [tag for tag in tags if tag not in rem]
    except TypeError:
        kept = [tag for tag in tags if tag not in removals]
    tags[:] = kept
    try:
        seen = set(tags)
        for tag in additions:
            try:
                if tag not in seen:
                    seen.add(tag)
                    tags.append(tag)
            except TypeError:
                if tag not in tags:
                    tags.append(tag)
    except TypeError:
        for tag in additions:
            if tag not in tags:
                tags.append(tag)
    return tags
