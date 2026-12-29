def summarize_http_status_families(status_codes):
    counts = {"1xx": 0, "2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "other": 0}
    for c in status_codes:
        if 100 <= c < 200:
            counts["1xx"] += 1
        elif 200 <= c < 300:
            counts["2xx"] += 1
        elif 300 <= c < 400:
            counts["3xx"] += 1
        elif 400 <= c < 500:
            counts["4xx"] += 1
        elif 500 <= c < 600:
            counts["5xx"] += 1
        else:
            counts["other"] += 1
    return counts
