from datetime import datetime


def filter_timestamps_after(timestamps, cutoff_iso):
    if not timestamps:
        return []
    cutoff = datetime.fromisoformat(cutoff_iso)
    return [ts for ts in timestamps if datetime.fromisoformat(ts) > cutoff]
