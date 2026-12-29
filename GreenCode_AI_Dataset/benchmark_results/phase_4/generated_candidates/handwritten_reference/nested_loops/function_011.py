def match_invoices_to_payments(invoices, payments):
    index = {}
    for pay in payments:
        key = (pay["vendor"], pay["amount"])
        if key not in index:
            index[key] = pay["ref"]
    return [(inv["id"], index.get((inv["vendor"], inv["amount"]))) for inv in invoices]
