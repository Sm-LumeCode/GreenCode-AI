def format_log_lines(messages, service_path):
    """Return messages prefixed with the upper-cased, slash-joined service path."""
    lines = []
    prefix = "/".join(service_path).upper()
    for message in messages:
        lines.append(f"[{prefix}] {message.strip()}")
    return lines