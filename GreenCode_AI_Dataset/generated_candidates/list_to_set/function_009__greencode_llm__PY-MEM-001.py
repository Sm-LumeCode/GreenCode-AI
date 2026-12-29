removals_set = set(removals)
tags[:] = [tag for tag in tags if tag not in removals_set]
current_set = set(tags)
for tag in additions:
    if tag not in current_set:
        tags.append(tag)
        current_set.add(tag)
return tags