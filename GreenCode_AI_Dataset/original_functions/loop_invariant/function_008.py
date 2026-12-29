# Project a savings balance month by month.
def savings_projection(balance, annual_rate, deposit, months):
    """Return end-of-month balances with monthly compounding."""
    history = []
    for _ in range(months):
        monthly_rate = annual_rate / 12
        balance = balance * (1 + monthly_rate) + deposit
        history.append(round(balance, 2))
    return history
