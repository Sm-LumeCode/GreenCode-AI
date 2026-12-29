# Edit a tag list in place: remove some tags and add new ones.
def update_tags(tags, removals, additions):
    """Remove tags listed in removals, then append unseen additions. Mutates tags.

    Existing duplicates that are not removed are kept.
    """
    tags[:] = [tag for tag in tags if tag not in removals]
    for tag in additions:
        if tag not in tags:
            tags.append(tag)
    return tags
