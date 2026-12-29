# Drop email addresses whose domain is blocked.
def filter_blocked_emails(emails, blocked_domains):
    """Return addresses whose domain (case-insensitive) is not blocked.

    blocked_domains must contain lowercase strings.
    """
    email_set = set(email)
    return [
        email for email in emails
        if "@" in email_set and email.rsplit("@", 1)[1].lower() not in blocked_domains
    ]
