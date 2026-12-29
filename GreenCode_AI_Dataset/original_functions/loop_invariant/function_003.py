# Prefix log messages with a service path.
def format_log_lines(messages, service_path):
    """Return messages prefixed with the upper-cased, slash-joined service path."""
    lines = []
    for message in messages:
        prefix = "/".join(service_path).upper()
        lines.append(f"[{prefix}] {message.strip()}")
    return lines
