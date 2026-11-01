"""
Sample user authentication service demonstrating computational bottleneck (PY-MEM-001).
"""

def filter_authorized_users(login_attempts, authorized_ids):
    """Filters incoming login attempts against a list of authorized IDs."""
    valid_count = 0
    # Bottleneck: linear search inside loop over a list container
    for user_id in login_attempts:
        if user_id in authorized_ids:
            valid_count += 1
    return valid_count


if __name__ == "__main__":
    attempts = [101, 102, 105, 999]
    auth_list = [101, 102, 103, 104, 105]
    result = filter_authorized_users(attempts, auth_list)
    print(f"Valid logins: {result}")
