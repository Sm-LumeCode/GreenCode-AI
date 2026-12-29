# Extract ticket numbers that follow a project prefix.
import re


def extract_ticket_numbers(lines, project):
    """Return digits from every PROJECT-123 style reference."""
    if not isinstance(lines, (list, tuple)):
        lines = list(lines)
    if not lines:
        return []
    pattern = re.compile(re.escape(project) + r"-(\d+)")
    numbers = []
    for line in lines:
        numbers.extend(pattern.findall(line))
    return numbers
