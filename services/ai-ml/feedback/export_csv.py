"""
Export Feedback JSONL records to CSV format.

CLI usage:
    python -m feedback.export_csv [input_jsonl] [output_csv]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Optional, Union

from feedback.schema import FeedbackEventV1

CSV_FIELDS = [
    "schema_version",
    "event_id",
    "timestamp",
    "finding_id",
    "language",
    "category",
    "rule_id",
    "code_region_hash",
    "decision",
    "reject_reason",
    "candidate_origin",
    "candidate_provider",
    "candidate_model",
    "candidate_transformation",
    "energy_value",
    "energy_unit",
    "energy_value_kind",
    "consent_telemetry",
    "consent_raw_code",
]


def export_feedback_to_csv(
    jsonl_path: Union[str, Path],
    csv_path: Union[str, Path],
    include_rotated: bool = True,
) -> int:
    """
    Read FeedbackEventV1 JSONL lines and write to CSV.
    Optionally includes rotated backup logs (e.g. feedback.1.jsonl, feedback.2.jsonl).
    Returns the number of rows exported.
    """
    in_path = Path(jsonl_path)
    out_path = Path(csv_path)

    parent = in_path.parent
    stem = in_path.stem
    suffix = in_path.suffix

    files_to_read: list[Path] = []
    if include_rotated and parent.exists():
        # Find all rotated files matching stem.<num>.suffix
        rotated_files = sorted(
            [p for p in parent.glob(f"{stem}.*{suffix}") if p != in_path],
            key=lambda p: int(p.name.replace(f"{stem}.", "").replace(suffix, "")) if p.name.replace(f"{stem}.", "").replace(suffix, "").isdigit() else 999,
            reverse=True,
        )
        files_to_read.extend(rotated_files)

    if in_path.exists():
        files_to_read.append(in_path)

    if not files_to_read:
        return 0

    rows: list[dict[str, object]] = []
    for file_path in files_to_read:
        with file_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = FeedbackEventV1.model_validate_json(line)
                    rows.append({
                        "schema_version": event.schema_version,
                        "event_id": event.event_id,
                        "timestamp": event.timestamp,
                        "finding_id": event.finding_id,
                        "language": event.language,
                        "category": event.category,
                        "rule_id": event.rule_id,
                        "code_region_hash": event.code_region_hash,
                        "decision": event.decision,
                        "reject_reason": event.reject_reason or "",
                        "candidate_origin": event.candidate.origin,
                        "candidate_provider": event.candidate.provider,
                        "candidate_model": event.candidate.model,
                        "candidate_transformation": event.candidate.transformation,
                        "energy_value": event.energy.value,
                        "energy_unit": event.energy.unit,
                        "energy_value_kind": event.energy.value_kind,
                        "consent_telemetry": event.consent.telemetry,
                        "consent_raw_code": event.consent.raw_code,
                    })
                except Exception:
                    continue

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export GreenCode AI feedback logs to CSV.")
    parser.add_argument("input", nargs="?", default="./feedback.jsonl", help="Input JSONL file")
    parser.add_argument("output", nargs="?", default="./feedback_export.csv", help="Output CSV file")
    args = parser.parse_args()

    count = export_feedback_to_csv(args.input, args.output)
    print(f"Exported {count} feedback records to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
