def function_034(operations, rules):
    """Choose the most specific access-control rule for each operation."""
    out = []
    for principal, action in operations:
        best, score = None, -1
        for rule_principal, rule_action, specificity, decision in rules:
            if rule_principal in (principal, "*") and rule_action in (action, "*") and specificity > score:
                best, score = decision, specificity
        out.append(best)
    return out
