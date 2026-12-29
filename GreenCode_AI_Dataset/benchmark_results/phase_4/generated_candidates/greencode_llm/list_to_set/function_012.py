def validate_csv_headers(headers, allowed_columns):
    allowed_set = set(allowed_columns)
    unknown = []
    for col in headers:
        if col not in allowed_set:
            unknown.append(col)
    return {"valid": len(unknown) == 0, "unknown": unknown}
