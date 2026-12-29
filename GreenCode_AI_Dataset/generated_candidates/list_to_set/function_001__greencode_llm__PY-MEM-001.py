blocked_set = set(blocked_domains)
    return [
        email for email in emails
        if "@" in email and email.rsplit("@", 1)[1].lower() not in blocked_set
    ]