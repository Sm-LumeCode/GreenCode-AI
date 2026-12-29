def has_critical_fault(stream_codes, critical_codes):
    crit = set(critical_codes)
    for code in stream_codes:
        if code in crit:
            return True
    return False
