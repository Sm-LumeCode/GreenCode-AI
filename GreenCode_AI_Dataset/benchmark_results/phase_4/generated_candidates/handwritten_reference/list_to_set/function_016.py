def has_required_role(user_roles, required_roles):
    required = set(required_roles)
    for role in user_roles:
        if role in required:
            return True
    return False
