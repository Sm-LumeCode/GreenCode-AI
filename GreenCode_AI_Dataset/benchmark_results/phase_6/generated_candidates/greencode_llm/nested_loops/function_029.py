seen = set()
for s in strings:
    l = len(s)
    if l in seen:
        return False
    seen.add(l)
return True
