"""
Consent-Gated Feedback Logger.

HARD RULES:
- Feedback logging defaults OFF.
- Enable ONLY when GREENCODE_FEEDBACK=on (or True / '1').
- Never store source code, regardless of raw-code consent.
- Event IDs and timestamps are generated at the persistence boundary.
- Stable SHA-256 code region hashing.
- Atomic appends with file rotation.
- Delete-all command for data erasure compliance.
"""
from __future__ import annotations

import json
import logging
import math
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Optional, Union
from uuid import uuid4

from app.config import Settings, settings as global_settings
from app.schemas.models import FeedbackRequest, FeedbackResponse
from feedback.schema import (
    CandidateFeedbackInfo,
    ConsentFlags,
    EnergyFeedbackInfo,
    FeedbackEventV1,
    compute_code_hash,
)

logger = logging.getLogger(__name__)

DEFAULT_MAX_LOG_BYTES = 5 * 1024 * 1024  # 5 MB
DEFAULT_BACKUP_COUNT = 5


class FeedbackLogger:
    """Versioned, consent-gated JSONL feedback logger."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        max_bytes: int = DEFAULT_MAX_LOG_BYTES,
        backup_count: int = DEFAULT_BACKUP_COUNT,
        log_path: Optional[Union[str, Path]] = None,
    ) -> None:
        self._settings = settings or global_settings
        if log_path is not None:
            self._log_path = Path(log_path).resolve()
        else:
            self._log_path = Path(self._settings.feedback_log_path).resolve()
        self._max_bytes = max_bytes
        self._backup_count = backup_count
        self._service_version = self._settings.service_version

    @property
    def log_path(self) -> Path:
        return self._log_path

    def is_enabled(self) -> bool:
        """
        Check if feedback logging is enabled.
        Defaults to OFF unless GREENCODE_FEEDBACK=on / true / 1.
        A custom log path never enables persistence by itself.
        """
        env_val = os.getenv("GREENCODE_FEEDBACK", "").strip().lower()
        if env_val in ("off", "false", "0", "disabled"):
            return False
        if env_val in ("on", "true", "1", "yes", "enabled"):
            return True
        if getattr(self._settings, "feedback_enabled", False) is True:
            return True
        return False

    def rotate_if_needed(self, incoming_bytes: int = 0) -> None:
        """
        Rotate log file if current size + incoming_bytes exceeds max_bytes.
        feedback.jsonl -> feedback.1.jsonl, etc.
        """
        if not self._log_path.exists():
            return

        current_size = self._log_path.stat().st_size
        if current_size + incoming_bytes <= self._max_bytes:
            return

        # Perform rotation
        parent = self._log_path.parent
        stem = self._log_path.stem
        suffix = self._log_path.suffix

        for i in range(self._backup_count - 1, 0, -1):
            sfn = parent / f"{stem}.{i}{suffix}"
            dfn = parent / f"{stem}.{i + 1}{suffix}"
            if sfn.exists():
                if dfn.exists():
                    dfn.unlink()
                sfn.rename(dfn)

        first_backup = parent / f"{stem}.1{suffix}"
        if first_backup.exists():
            first_backup.unlink()
        self._log_path.rename(first_backup)

    def log_event(self, event: FeedbackEventV1) -> bool:
        """
        Log a versioned schema v1 feedback event.
        Returns True if logged, False if blocked by gate/opt-out.
        """
        if not self.is_enabled():
            logger.info("Feedback logging rejected: GREENCODE_FEEDBACK is not enabled.")
            return False

        # Revalidate even model_construct-created instances at the persistence
        # boundary, and omit the deprecated raw_code key entirely.
        try:
            safe_event = FeedbackEventV1.model_validate(
                event.model_dump(mode="python", exclude={"raw_code"})
            )
        except (TypeError, ValueError):
            logger.info("Feedback event rejected by privacy schema.")
            return False
        if not safe_event.consent.telemetry:
            logger.info("Feedback logging rejected: Developer telemetry consent flag is False.")
            return False
        record = safe_event.model_dump(
            mode="json",
            exclude={"raw_code": True, "consent": {"raw_code": True}},
        )
        return self._append_record(record)

    def _append_record(self, record: Mapping[str, object]) -> bool:
        """Append an internal, already-sanitized record with server metadata.

        IDs and timestamps are authoritative only when produced here. The
        allowed schema has no alternate ID/time fields; remove likely legacy
        aliases as defense in depth before serializing.
        """
        persisted = dict(record)
        for alias in (
            "id", "event_identifier", "created_at", "created", "event_timestamp",
            "timestamp_utc", "logged_at",
        ):
            persisted.pop(alias, None)
        persisted["event_id"] = str(uuid4())
        persisted["timestamp"] = datetime.now(timezone.utc).isoformat(
            timespec="microseconds"
        ).replace("+00:00", "Z")
        try:
            record_json = json.dumps(persisted, allow_nan=False) + "\n"
            payload_bytes = record_json.encode("utf-8")
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            self.rotate_if_needed(len(payload_bytes))
            with self._log_path.open("a", encoding="utf-8") as fh:
                fh.write(record_json)
                fh.flush()
                os.fsync(fh.fileno())
            return True
        except (OSError, TypeError, ValueError) as exc:
            logger.error("Failed to append feedback record: %s", exc)
            return False

    def log(self, request: FeedbackRequest) -> FeedbackResponse:
        """
        Compatibility method for HTTP API / Member 3 client requests.
        """
        if not self.is_enabled():
            return FeedbackResponse(
                service_version=self._service_version,
                logged=False,
                message="Feedback logging disabled (GREENCODE_FEEDBACK!=on).",
            )

        if not request.consent:
            return FeedbackResponse(
                service_version=self._service_version,
                logged=False,
                message="Feedback not logged: consent was not given.",
            )

        permitted_features = {
            "loop_depth", "cyclomatic_complexity", "nesting_depth",
            "iteration_count_estimate", "container_size_estimate", "has_membership_test",
        }
        supplied_features = request.features_snapshot or {}
        safe_features: dict[str, bool | int | float] = {}
        for key, value in supplied_features.items():
            if key not in permitted_features or not isinstance(value, (bool, int, float)):
                continue
            if isinstance(value, float) and (not math.isfinite(value) or abs(value) > 1_000_000_000):
                continue
            if isinstance(value, int) and not isinstance(value, bool) and abs(value) > 1_000_000_000:
                continue
            safe_features[key] = value
        candidate_hash = compute_code_hash(request.candidate_id)
        record = {
            "candidate_hash": candidate_hash,
            "opportunity_hash": compute_code_hash(request.opportunity_id),
            "decision": request.decision,
            "pattern": "PY-MEM-001" if request.pattern == "PY-MEM-001" else None,
            "score": request.score,
            "features_snapshot": safe_features,
            "schema_version": "1.0",
            "finding_id": compute_code_hash(request.opportunity_id),
            "code_region_hash": request.code_region_hash if request.code_region_hash else None,
            "language": "python",
            "category": "efficiency",
            "rule_id": "PY-MEM-001",
            "candidate": {
                "origin": "client_recorded",
                "provider": "unknown",
                "model": "unknown",
                "transformation": "list_to_set" if request.pattern == "PY-MEM-001" else "unknown",
            },
            "energy": {"value": 0.0, "unit": "J", "value_kind": "unavailable"},
            "consent": {"telemetry": True},
        }

        if self._append_record(record):
            return FeedbackResponse(
                service_version=self._service_version,
                logged=True,
                message="Feedback logged successfully.",
            )
        return FeedbackResponse(
            service_version=self._service_version,
            logged=False,
            message="Feedback logging failed.",
        )

    def delete_all(self) -> int:
        """
        Delete-all command: deletes active and rotated feedback files.
        Returns count of removed files.
        """
        deleted_count = 0
        parent = self._log_path.parent
        stem = self._log_path.stem
        suffix = self._log_path.suffix

        if self._log_path.exists():
            self._log_path.unlink()
            deleted_count += 1

        for i in range(1, self._backup_count + 5):
            backup = parent / f"{stem}.{i}{suffix}"
            if backup.exists():
                backup.unlink()
                deleted_count += 1

        return deleted_count

    def read_all_events(self) -> list[FeedbackEventV1]:
        """Read all logged events across current and rotated files in chronological order."""
        events: list[FeedbackEventV1] = []
        parent = self._log_path.parent
        stem = self._log_path.stem
        suffix = self._log_path.suffix

        # Read older rotated logs first
        for i in range(self._backup_count, 0, -1):
            rotated = parent / f"{stem}.{i}{suffix}"
            if rotated.exists():
                with rotated.open("r", encoding="utf-8") as fh:
                    for line in fh:
                        line = line.strip()
                        if line:
                            events.append(FeedbackEventV1.model_validate_json(line))

        if self._log_path.exists():
            with self._log_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        events.append(FeedbackEventV1.model_validate_json(line))

        return events
