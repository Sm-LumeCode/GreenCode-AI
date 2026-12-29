# Extract ticket numbers that follow a project prefix.
import re


def extract_ticket_numbers(lines, project):
    """Return digits from every PROJECT-123 style reference."""
    numbers = []
    for line in lines:
        pattern = re.compile(re.escape(project) + r"-(\d+)")
        numbers.extend(pattern.findall(line))
    return numbers
