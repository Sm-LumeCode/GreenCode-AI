"""Tests for feedback logger — consent gate and privacy invariants."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.config import Settings
from app.schemas.models import FeedbackRequest
from feedback.logger import FeedbackLogger


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        GREENCODE_MODE="live",
        FEEDBACK_LOG_PATH=str(tmp_path / "feedback.jsonl"),
    )


class TestConsentGate:
    def test_no_log_without_consent(self, tmp_path):
        logger = FeedbackLogger(_settings(tmp_path))
        req = FeedbackRequest(
            candidate_id="c1",
            opportunity_id="o1",
            decision="accept",
            consent=False,
        )
        resp = logger.log(req)
        assert resp.logged is False
        assert not (tmp_path / "feedback.jsonl").exists()

    def test_log_with_consent(self, tmp_path):
        logger = FeedbackLogger(_settings(tmp_path))
        req = FeedbackRequest(
            candidate_id="c1",
            opportunity_id="o1",
            decision="accept",
            consent=True,
        )
        resp = logger.log(req)
        assert resp.logged is True
        assert (tmp_path / "feedback.jsonl").exists()


class TestPrivacyInvariants:
    def test_raw_candidate_id_not_in_log(self, tmp_path):
        """Raw candidate_id must not appear in the log file."""
        candidate_id = "my-secret-candidate-id"
        logger = FeedbackLogger(_settings(tmp_path))
        req = FeedbackRequest(
            candidate_id=candidate_id,
            opportunity_id="o1",
            decision="reject",
            consent=True,
        )
        logger.log(req)
        content = (tmp_path / "feedback.jsonl").read_text()
        assert candidate_id not in content

    def test_log_contains_hash_not_plaintext(self, tmp_path):
        import hashlib
        candidate_id = "c-hash-test"
        expected_hash = hashlib.sha256(candidate_id.encode()).hexdigest()
        logger = FeedbackLogger(_settings(tmp_path))
        req = FeedbackRequest(
            candidate_id=candidate_id,
            opportunity_id="o1",
            decision="accept",
            consent=True,
        )
        logger.log(req)
        record = json.loads((tmp_path / "feedback.jsonl").read_text().strip())
        assert record["candidate_hash"] == expected_hash

    def test_multiple_entries_appended(self, tmp_path):
        logger = FeedbackLogger(_settings(tmp_path))
        for decision in ["accept", "reject", "accept"]:
            req = FeedbackRequest(
                candidate_id=f"c-{decision}",
                opportunity_id="o1",
                decision=decision,  # type: ignore[arg-type]
                consent=True,
            )
            logger.log(req)
        lines = (tmp_path / "feedback.jsonl").read_text().strip().splitlines()
        assert len(lines) == 3
