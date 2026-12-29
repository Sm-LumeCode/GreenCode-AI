# Prefix log messages with a service path.
def format_log_lines(messages, service_path):
    """Return messages prefixed with the upper-cased, slash-joined service path."""
    if not isinstance(messages, (list, tuple)):
        messages = list(messages)
    if not messages:
        return []
    prefix = "/".join(service_path).upper()
    return [f"[{prefix}] {message.strip()}" for message in messages]
