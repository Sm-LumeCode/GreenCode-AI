# Running balance per account after each transaction.
def running_balances(transactions):
    """For each (account, amount), return that account's balance so far."""
    balances = []
    for index, (account, _) in enumerate(transactions):
        history = transactions[:index + 1]
        balances.append(sum(amount for name, amount in history if name == account))
    return balances
