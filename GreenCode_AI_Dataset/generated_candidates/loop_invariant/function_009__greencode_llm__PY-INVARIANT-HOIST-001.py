accepted = []
limit = config["limits"]["max"] * config["scale"]
for value in values:
    if value <= limit:
        accepted.append(value)
    else:
        on_reject(value)
return accepted