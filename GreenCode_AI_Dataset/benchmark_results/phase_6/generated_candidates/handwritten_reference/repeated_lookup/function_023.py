def map_priority_weights(codes, code_names, weights):
    mapping = {}
    for name, w in zip(code_names, weights):
        if name not in mapping:
            mapping[name] = w
    return [mapping.get(code, 0) for code in codes]
