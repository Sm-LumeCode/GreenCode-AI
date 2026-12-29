suggestions = {}
for prefix in queries:
    matches = [word for word in vocabulary if word.startswith(prefix)]
    suggestions[prefix] = matches
return suggestions