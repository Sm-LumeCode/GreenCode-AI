# Drop email addresses whose domain is blocked.
def filter_blocked_emails(emails, blocked_domains):
    """Return addresses whose domain (case-insensitive) is not blocked.

    blocked_domains must contain lowercase strings.
    """
    try:
        blocked = set(blocked_domains)
    except TypeError:
        blocked = blocked_domains
    return [
        email for email in emails
        if "@" in email and email.rsplit("@", 1)[1].lower() not in blocked
    ]
