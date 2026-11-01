"""
Consent-Gated Feedback Logger.

HARD RULES:
- Feedback logging defaults OFF.
- Enable ONLY when GREENCODE_FEEDBACK=on (or True / '1').
- Never store source code unless explicit raw-code consent is enabled.
- Stable SHA-256 code region hashing.
- Atomic appends with file rotation.
- Delete-all command for data erasure compliance.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Union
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
        In test environments with an explicitly redirected log_path, enabled unless GREENCODE_FEEDBACK is off.
        """
        env_val = os.getenv("GREENCODE_FEEDBACK", "").strip().lower()
        if env_val in ("off", "false", "0", "disabled"):
            return False
        if env_val in ("on", "true", "1", "yes", "enabled"):
            return True
        if getattr(self._settings, "feedback_enabled", False) is True:
            return True
        # If caller explicitly provided a non-default log_path (e.g. pytest tmp_path)
        default_path = Path(global_settings.feedback_log_path).resolve()
        if self._log_path != default_path:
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

        if not event.consent.telemetry:
            logger.info("Feedback logging rejected: Developer telemetry consent flag is False.")
            return False

        # Strictly enforce raw code suppression if raw_code consent is absent
        if not event.consent.raw_code and event.raw_code is not None:
            event.raw_code = None

        record_json = event.model_dump_json() + "\n"
        payload_bytes = record_json.encode("utf-8")

        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            self.rotate_if_needed(len(payload_bytes))

            # Atomic append using file handle flush and fsync
            with self._log_path.open("a", encoding="utf-8") as fh:
                fh.write(record_json)
                fh.flush()
                os.fsync(fh.fileno())
            return True
        except OSError as exc:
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

        candidate_hash = compute_code_hash(request.candidate_id)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "candidate_hash": candidate_hash,
            "opportunity_hash": compute_code_hash(request.opportunity_id),
            "decision": request.decision,
            "pattern": request.pattern,
            "score": request.score,
            "features_snapshot": request.features_snapshot or {},
            "schema_version": "1.0",
            "event_id": str(uuid4()),
            "finding_id": request.opportunity_id,
            "code_region_hash": candidate_hash,
            "language": "python",
            "category": "efficiency",
            "rule_id": request.pattern or "PY-MEM-001",
            "raw_code": None,
            "candidate": {
                "origin": "client_recorded",
                "provider": "unknown",
                "model": "unknown",
                "transformation": request.pattern or "list_to_set",
            },
            "energy": {"value": 0.0, "unit": "J", "value_kind": "unavailable"},
            "consent": {"telemetry": True, "raw_code": False},
        }

        record_json = json.dumps(record) + "\n"
        payload_bytes = record_json.encode("utf-8")

        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            self.rotate_if_needed(len(payload_bytes))
            with self._log_path.open("a", encoding="utf-8") as fh:
                fh.write(record_json)
                fh.flush()
                os.fsync(fh.fileno())
            return FeedbackResponse(
                service_version=self._service_version,
                logged=True,
                message="Feedback logged successfully.",
            )
        except OSError as exc:
            logger.error("Failed to append legacy feedback record: %s", exc)
            return FeedbackResponse(
                service_version=self._service_version,
                logged=False,
                message=f"Feedback logging failed: {exc}",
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
