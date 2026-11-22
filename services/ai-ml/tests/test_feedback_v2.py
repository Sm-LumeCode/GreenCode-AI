"""
Tests for Feedback Logger Schema v1 and Consent Gates (PART A).

Verifies:
1. Opt-out writes nothing when GREENCODE_FEEDBACK is unset or off.
2. Opt-out writes nothing when telemetry consent is False.
3. Accepted, rejected, and stale events validate according to schema v1.
4. Raw code is never persisted, even with raw_code consent.
5. Code region hash is stable SHA-256.
6. Atomic append and file rotation work under capacity limit.
7. Delete-all removes all feedback records and backup files.
"""
from __future__ import annotations

import os
import sys
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import UUID
import pytest

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from feedback.schema import (
    CandidateFeedbackInfo,
    ConsentFlags,
    DecisionType,
    EnergyFeedbackInfo,
    FeedbackEventV1,
    compute_code_hash,
)
from feedback.logger import FeedbackLogger
from feedback.export_csv import export_feedback_to_csv
from app.schemas.models import FeedbackRequest


@pytest.fixture
def clean_feedback_env(tmp_path, monkeypatch):
    """Fixture providing isolated feedback environment."""
    log_file = tmp_path / "test_feedback.jsonl"
    monkeypatch.setenv("GREENCODE_FEEDBACK", "on")
    logger = FeedbackLogger(log_path=log_file, max_bytes=1024, backup_count=3)
    return logger, log_file


def _create_sample_event(
    decision: DecisionType = "accepted",
    reject_reason: Literal["unsafe", "test_failure", "not_useful", "stale", "other"] | None = None,
    consent_telemetry: bool = True,
    consent_raw: bool = False,
    raw_code: str | None = None,
) -> FeedbackEventV1:
    return FeedbackEventV1(
        finding_id=compute_code_hash("finding-test-001"),
        language="python",
        category="efficiency",
        rule_id="PY-MEM-001",
        code_region_hash=compute_code_hash("for x in l: if x in targets: pass"),
        raw_code=raw_code,
        features={"loop_depth": 1, "complexity": 3},
        scores={"score": 0.85, "rank": 1},
        candidate=CandidateFeedbackInfo(
            origin="llm",
            provider="groq",
            model="llama3-8b-8192",
            transformation="list_to_set",
        ),
        verification={"passed": True, "tests_run": 5},
        benchmark={"speedup": 2.4, "measured": True},
        energy=EnergyFeedbackInfo(value=0.15, unit="J", value_kind="measured"),
        decision=decision,
        reject_reason=reject_reason,
        consent=ConsentFlags(telemetry=consent_telemetry, raw_code=consent_raw),
    )


class TestFeedbackConsentGates:
    def test_opt_out_env_disabled_writes_nothing(self, tmp_path, monkeypatch):
        """When GREENCODE_FEEDBACK is off, logging must write nothing."""
        monkeypatch.setenv("GREENCODE_FEEDBACK", "off")
        log_file = tmp_path / "disabled.jsonl"
        logger = FeedbackLogger(log_path=log_file)

        event = _create_sample_event(consent_telemetry=True)
        result = logger.log_event(event)

        assert result is False
        assert not log_file.exists()

    def test_opt_out_telemetry_consent_false_writes_nothing(self, clean_feedback_env):
        """When event telemetry consent is False, logging must write nothing."""
        logger, log_file = clean_feedback_env
        event = _create_sample_event(consent_telemetry=False)

        result = logger.log_event(event)
        assert result is False
        assert not log_file.exists()


class TestFeedbackSchemaValidation:
    def test_accepted_event_validates_and_persists(self, clean_feedback_env):
        logger, log_file = clean_feedback_env
        event = _create_sample_event(decision="accepted")

        ok = logger.log_event(event)
        assert ok is True
        assert log_file.exists()

        records = logger.read_all_events()
        assert len(records) == 1
        rec = records[0]
        assert rec.decision == "accepted"
        assert rec.candidate.provider == "groq"
        assert rec.energy.value == 0.15
        assert rec.raw_code is None

    def test_rejected_event_validates_with_reason(self, clean_feedback_env):
        logger, log_file = clean_feedback_env
        event = _create_sample_event(
            decision="rejected",
            reject_reason="unsafe",
        )

        ok = logger.log_event(event)
        assert ok is True

        records = logger.read_all_events()
        assert len(records) == 1
        assert records[0].decision == "rejected"
        assert records[0].reject_reason == "unsafe"

    def test_stale_event_validates(self, clean_feedback_env):
        logger, log_file = clean_feedback_env
        event = _create_sample_event(decision="stale")

        ok = logger.log_event(event)
        assert ok is True

        records = logger.read_all_events()
        assert len(records) == 1
        assert records[0].decision == "stale"


class TestRawCodeSuppression:
    def test_raw_code_absent_by_default(self, clean_feedback_env):
        """Raw code must be stripped even if provided unless raw_code consent is True."""
        logger, log_file = clean_feedback_env
        event = _create_sample_event(
            consent_raw=False,
            raw_code="secret_code_to_strip = 12345",
        )

        assert event.raw_code is None  # Pydantic validator stripped it

        ok = logger.log_event(event)
        assert ok is True

        records = logger.read_all_events()
        assert records[0].raw_code is None
        assert '"raw_code"' not in log_file.read_text(encoding="utf-8")
        assert "secret_code_to_strip = 12345" not in log_file.read_text(encoding="utf-8")

    def test_raw_code_never_persisted_even_when_consented(self, clean_feedback_env):
        """Raw-code consent cannot authorize source persistence."""
        logger, log_file = clean_feedback_env
        snippet = "targets_set = set(targets)"
        event = _create_sample_event(
            consent_raw=True,
            raw_code=snippet,
        )

        assert event.raw_code is None
        ok = logger.log_event(event)
        assert ok is True

        records = logger.read_all_events()
        assert records[0].raw_code is None
        assert '"raw_code"' not in log_file.read_text(encoding="utf-8")
        assert snippet not in log_file.read_text(encoding="utf-8")

    @pytest.mark.parametrize("field,value", [
        ("file_path", "C:/Users/alice/private.py"),
        ("symbol", "customer_secret"),
        ("features", {"unexpected": "secret"}),
        ("scores", {"nested": {"secret": "value"}}),
        ("verification", {"details": ["private source"]}),
        ("benchmark", {"api_key": "gsk_secret"}),
    ])
    def test_privacy_schema_rejects_adversarial_payload_fields(self, field, value):
        payload = _create_sample_event().model_dump()
        payload[field] = value
        with pytest.raises(ValueError):
            FeedbackEventV1.model_validate(payload)


def _assert_generated_metadata(record, serialized: str, attacker_values: list[str]) -> None:
    event_id = record["event_id"]
    assert str(UUID(event_id)) == event_id
    timestamp = record["timestamp"]
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert parsed.tzinfo == timezone.utc
    assert timestamp == parsed.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    for value in attacker_values:
        if value:
            assert value not in serialized


class TestPersistenceGeneratedMetadata:
    @pytest.mark.parametrize("attacker_value", [
        "../../private/secrets.txt",
        "/home/user/.ssh/id_rsa",
        r"C:\Users\user\secrets.txt",
        "__import__('os').system('leak')",
        "SENSITIVE_MARKER_" + ("x" * 100_000),
        "",
        "not-a-timestamp",
        'line one\n{"event_id":"injected","timestamp":"forged"}',
        "internal_symbol_password_token",
    ], ids=["relative-path", "posix-path", "windows-path", "code-injection", "oversized-marker", "empty", "invalid-timestamp", "json-injection", "secret-like-symbol"])
    def test_direct_logger_replaces_attacker_metadata_before_disk_write(
        self, clean_feedback_env, attacker_value
    ):
        logger, log_file = clean_feedback_env
        event = _create_sample_event(consent_raw=True, raw_code="private source marker").model_copy(
            update={"event_id": attacker_value, "timestamp": attacker_value}
        )

        assert logger.log_event(event) is True
        lines = log_file.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        _assert_generated_metadata(record, lines[0], [attacker_value, "private source marker"])
        assert "raw_code" not in record
        assert "raw_code" not in record["consent"]

    def test_manually_constructed_modified_event_and_alternate_fields_are_not_persisted(
        self, clean_feedback_env
    ):
        logger, log_file = clean_feedback_env
        valid = _create_sample_event(consent_raw=True, raw_code="raw-source-marker")
        event = valid.model_copy(update={
            "event_id": "../../private/secrets.txt",
            "timestamp": "\n{\"injected\":true}",
            "raw_code": "raw-source-marker",
            "event_identifier": "alternate-id-secret",
            "created_at": "alternate-time-secret",
        })

        assert logger.log_event(event) is True
        serialized = log_file.read_text(encoding="utf-8")
        lines = serialized.splitlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        _assert_generated_metadata(
            record,
            serialized,
            ["../../private/secrets.txt", "injected", "alternate-id-secret", "alternate-time-secret", "raw-source-marker"],
        )
        assert "event_identifier" not in record
        assert "created_at" not in record
        assert "raw_code" not in record

    def test_two_events_have_unique_generated_metadata(self, clean_feedback_env):
        _, log_file = clean_feedback_env
        logger = FeedbackLogger(log_path=log_file, max_bytes=1_000_000)
        assert logger.log_event(_create_sample_event()) is True
        assert logger.log_event(_create_sample_event()) is True
        records = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
        assert len(records) == 2
        assert records[0]["event_id"] != records[1]["event_id"]
        for record in records:
            _assert_generated_metadata(record, json.dumps(record), [])

    def test_compatibility_api_logger_also_generates_metadata_at_append(self, clean_feedback_env):
        logger, log_file = clean_feedback_env
        response = logger.log(FeedbackRequest(
            candidate_id="path-like-candidate-id",
            opportunity_id="symbol-like-opportunity-id",
            decision="accept",
            consent=True,
        ))
        assert response.logged is True
        serialized = log_file.read_text(encoding="utf-8").strip()
        record = json.loads(serialized)
        _assert_generated_metadata(
            record, serialized, ["path-like-candidate-id", "symbol-like-opportunity-id"]
        )


class TestCodeHashStability:
    def test_code_hash_is_stable_sha256(self):
        code = "for x in items:\n    if x in targets:\n        pass\n"
        hash1 = compute_code_hash(code)
        hash2 = compute_code_hash(code)
        assert hash1 == hash2
        assert len(hash1) == 64
        assert hash1 == "e8767ba82f9e4c08e66793d72576d449f2f34668909ec8b03f75b8d135e6ec72"


class TestAtomicAppendAndRotation:
    def test_rotation_creates_backup_files(self, tmp_path, monkeypatch):
        """File rotates when max_bytes threshold is crossed."""
        monkeypatch.setenv("GREENCODE_FEEDBACK", "on")
        log_file = tmp_path / "rotating_feedback.jsonl"
        # max_bytes allows ~1.5 events before rotating, backup_count=5 retains all
        logger = FeedbackLogger(log_path=log_file, max_bytes=1000, backup_count=5)

        for i in range(5):
            ev = _create_sample_event(decision="accepted")
            ev.finding_id = compute_code_hash(f"finding-{i}")
            logger.log_event(ev)

        assert log_file.exists()
        rotated_1 = tmp_path / "rotating_feedback.1.jsonl"
        assert rotated_1.exists()

        all_events = logger.read_all_events()
        assert len(all_events) == 5

    def test_export_to_csv(self, clean_feedback_env, tmp_path):
        logger, log_file = clean_feedback_env
        for i in range(3):
            logger.log_event(_create_sample_event(decision="accepted"))

        csv_file = tmp_path / "export.csv"
        rows = export_feedback_to_csv(log_file, csv_file)
        assert rows == 3
        assert csv_file.exists()
        lines = csv_file.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 4  # Header + 3 rows


class TestDeleteAllRecords:
    def test_delete_all_removes_logs_and_backups(self, tmp_path, monkeypatch):
        monkeypatch.setenv("GREENCODE_FEEDBACK", "on")
        log_file = tmp_path / "delete_test.jsonl"
        logger = FeedbackLogger(log_path=log_file, max_bytes=200, backup_count=3)

        for _ in range(4):
            logger.log_event(_create_sample_event())

        assert log_file.exists()
        deleted = logger.delete_all()
        assert deleted >= 1
        assert not log_file.exists()
        assert len(logger.read_all_events()) == 0
