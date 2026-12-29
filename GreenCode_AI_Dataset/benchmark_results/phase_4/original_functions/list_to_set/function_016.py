"""LTS_016: Check whether any user role satisfies a required permission list.

Contract:
- Inputs: user_roles (list[str]), required_roles (list[str])
- Output: bool (True if at least one role overlaps, False otherwise).
- Edge cases: either list empty returns False; exact case-sensitive match.
- Note: Early exit on first match may make set conversion slower on small inputs.
"""


def has_required_role(user_roles, required_roles):
    for role in user_roles:
        if role in required_roles:
            return True
    return False
