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
        GREENCODE_FEEDBACK_ENABLED=True,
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

    def test_feedback_snapshot_allowlist_and_region_hash_unavailable(self, tmp_path):
        logger = FeedbackLogger(_settings(tmp_path))
        request = FeedbackRequest(
            candidate_id="candidate-secret",
            opportunity_id="o1",
            decision="reject",
            consent=True,
            features_snapshot={
                "loop_depth": 2,
                "source_code": "API_KEY=very-secret",
                "file_path": "C:\\private\\file.py",
                "symbol": "private_symbol",
                "nested": {"secret": "do-not-store"},
            },
        )
        assert logger.log(request).logged
        content = (tmp_path / "feedback.jsonl").read_text()
        record = json.loads(content)
        assert record["features_snapshot"] == {"loop_depth": 2}
        assert record["code_region_hash"] is None
        assert record["finding_id"] != "o1"
        for sensitive in ("API_KEY", "very-secret", "private_symbol", "do-not-store", "C:\\\\private"):
            assert sensitive not in content

    def test_unknown_top_level_feedback_fields_rejected(self):
        with pytest.raises(Exception):
            FeedbackRequest.model_validate({
                "candidate_id": "c1", "opportunity_id": "o1", "decision": "accept",
                "consent": True, "raw_code": "source code",
            })

    def test_custom_path_does_not_enable_server_logging(self, tmp_path, monkeypatch):
        monkeypatch.delenv("GREENCODE_FEEDBACK", raising=False)
        logger = FeedbackLogger(Settings(GREENCODE_MODE="live", FEEDBACK_LOG_PATH=str(tmp_path / "x.jsonl")))
        response = logger.log(FeedbackRequest(
            candidate_id="c1", opportunity_id="o1", decision="accept", consent=True,
        ))
        assert response.logged is False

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
