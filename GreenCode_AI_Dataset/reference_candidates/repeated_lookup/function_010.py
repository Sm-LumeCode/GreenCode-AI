# Running balance per account after each transaction.
def running_balances(transactions):
    """For each (account, amount), return that account's balance so far."""
    totals = {}
    balances = []
    for account, amount in transactions:
        new_total = totals.get(account, 0) + amount
        totals[account] = new_total
        balances.append(new_total)
    return balances
