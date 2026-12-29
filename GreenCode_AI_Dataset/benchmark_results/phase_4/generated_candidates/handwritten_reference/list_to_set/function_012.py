def validate_csv_headers(headers, allowed_columns):
    allowed = set(allowed_columns)
    unknown = [col for col in headers if col not in allowed]
    return {"valid": len(unknown) == 0, "unknown": unknown}
