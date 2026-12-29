seen_set = set()
result = []
for code in reversed(error_codes):
    if code not in seen_set:
        seen_set.add(code)
        result.append(code)
result.reverse()
return result
