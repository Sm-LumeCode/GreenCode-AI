# Build an index of payments keyed by (vendor, amount) to ref, keeping first occurrence
payment_index = {}
for pay in payments:
    key = (pay["vendor"], pay["amount"])
    payment_index.setdefault(key, pay["ref"])
# Match invoices to payments using the index
matches = []
for inv in invoices:
    key = (inv["vendor"], inv["amount"])
    ref = payment_index.get(key)
    matches.append((inv["id"], ref))
return matches
