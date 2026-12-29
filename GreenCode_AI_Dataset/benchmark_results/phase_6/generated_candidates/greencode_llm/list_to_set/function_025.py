def has_critical_fault(stream_codes, critical_codes):
    critical_set = set(critical_codes)
    for code in stream_codes:
        if code in critical_set:
            return True
    return False
