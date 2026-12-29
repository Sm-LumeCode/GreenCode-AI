# Running balance per account after each transaction.
def running_balances(transactions):
    """For each (account, amount), return that account's balance so far."""
    balances = []
    seen = set()
    seen_duplicates = set()
    for index, value in enumerate(transactions):
        if value in seen and value not in seen_duplicates:
            duplicates.append(value)
            seen_duplicates.add(value)
        seen.add(value)
    return balances
