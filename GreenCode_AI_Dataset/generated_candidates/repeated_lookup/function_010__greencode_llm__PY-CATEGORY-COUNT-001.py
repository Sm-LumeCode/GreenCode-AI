balances = []
current_balances = {}
for account, amount in transactions:
    current_balances[account] = current_balances.get(account, 0) + amount
    balances.append(current_balances[account])
return balances