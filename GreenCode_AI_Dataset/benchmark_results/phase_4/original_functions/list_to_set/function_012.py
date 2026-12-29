"""LTS_012: Validate CSV header columns against an allowed schema list.

Contract:
- Inputs: headers (list[str]), allowed_columns (list[str])
- Output: dict with keys 'valid' (bool), 'unknown' (list[str] in header order,
  preserving duplicates).
- Edge cases: empty headers (valid=True), empty allowed_columns, duplicate
  unknown columns, exact case-sensitive match.
- Note: Small schemas may make set conversion neutral or slower.
"""


def validate_csv_headers(headers, allowed_columns):
    unknown = []
    for col in headers:
        if col not in allowed_columns:
            unknown.append(col)
    return {"valid": len(unknown) == 0, "unknown": unknown}
