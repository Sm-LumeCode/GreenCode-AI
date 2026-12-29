import datetime

def function_032(values, offset_minutes):
    """Convert timestamp strings using one fixed timezone offset."""
    out = []
    for value in values:
        dt = datetime.datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        out.append((dt - datetime.timedelta(minutes=offset_minutes)).isoformat())
    return out
