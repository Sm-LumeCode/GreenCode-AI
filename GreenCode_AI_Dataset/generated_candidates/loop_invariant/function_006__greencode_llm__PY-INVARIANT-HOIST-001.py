import re

def extract_ticket_numbers(lines, project):
    """Return digits from every PROJECT-123 style reference."""
    numbers = []
    pattern = re.compile(re.escape(project) + r"-(\d+)")
    for line in lines:
        numbers.extend(pattern.findall(line))
    return numbers