# Project a savings balance month by month.
def savings_projection(balance, annual_rate, deposit, months):
    """Return end-of-month balances with monthly compounding."""
    if months <= 0:
        return []
    monthly_rate = annual_rate / 12
    growth = 1 + monthly_rate
    history = []
    for _ in range(months):
        balance = balance * growth + deposit
        history.append(round(balance, 2))
    return history
