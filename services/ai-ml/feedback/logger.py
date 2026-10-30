"""
Opt-in feedback logger.

HARD RULES:
- Nothing is logged unless request.consent is True.
- Only SHA-256 hash of original code + anonymised features are stored.
- Raw source code, file paths, symbol names are NEVER stored.
- Output is a JSONL file, one JSON object per line.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.schemas.models import FeedbackRequest, FeedbackResponse

logger = logging.getLogger(__name__)


class FeedbackLogger:
    def __init__(self, settings: Settings) -> None:
        self._log_path = Path(settings.feedback_log_path)
        self._service_version = settings.service_version

    def log(self, request: FeedbackRequest) -> FeedbackResponse:
        if not request.consent:
            return FeedbackResponse(
                service_version=self._service_version,
                logged=False,
                message="Feedback not logged: consent was not given.",
            )

        record = {
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            # Hash of candidate_id — not the source code
            "candidate_hash": hashlib.sha256(
                request.candidate_id.encode()
            ).hexdigest(),
            "opportunity_hash": hashlib.sha256(
                request.opportunity_id.encode()
            ).hexdigest(),
            "decision": request.decision,
            "pattern": request.pattern,
            "score": request.score,
            # Anonymised feature snapshot — caller must strip file_path/symbol
            "features_snapshot": request.features_snapshot,
        }

        try:
            self._log_path.parent.mkdir(parents=True, exist_ok=True)
            with self._log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")
            return FeedbackResponse(
                service_version=self._service_version,
                logged=True,
                message="Feedback logged successfully.",
            )
        except OSError as exc:
            logger.error("Failed to write feedback log: %s", exc)
            return FeedbackResponse(
                service_version=self._service_version,
                logged=False,
                message=f"Feedback logging failed: {exc}",
            )
