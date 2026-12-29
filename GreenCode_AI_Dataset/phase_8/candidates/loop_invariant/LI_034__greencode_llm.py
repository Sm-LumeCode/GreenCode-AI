indices = range(len(weights))
return [sum(row[i] * weights[i] for i in indices) for row in rows]