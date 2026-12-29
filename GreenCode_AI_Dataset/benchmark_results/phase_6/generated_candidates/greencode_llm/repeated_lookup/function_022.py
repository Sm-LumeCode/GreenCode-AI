seen = set()
for w in words:
    if w in seen:
        return w
    seen.add(w)
return None
