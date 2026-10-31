"""
Tests for api/models.py Pydantic v2 schemas:
- Round-trip serialisation
- Malformed payload rejection
- Strict-schema invariants for Groq structured outputs
"""
from __future__ import annotations

import json
from typing import Any
import pytest
from pydantic import ValidationError

from api.models import (
    Candidate,
    CandidateRankInput,
    CodeFeatureVector,
    DetectRequest,
    DetectResponse,
    ErrorResponse,
    FeedbackRecord,
    Finding,
    GenerateRequest,
    MetricValue,
    RankRequest,
    RankResponse,
    RankedCandidate,
    ScoreBreakdown,
    SourceRange,
    ValueKind,
    strict_json_schema,
)


# ─────────────────────────────────────────────────────────────
#  1. Round-trip Serialisation Tests
# ─────────────────────────────────────────────────────────────

class TestRoundTripSerialisation:
    def test_finding_round_trip(self) -> None:
        finding = Finding(
            file_path="src/utils.py",
            symbol="calc_sum",
            pattern="R-LOOP-NESTED",
            message="Nested loop detected in calculation path.",
            severity="high",
            line_start=15,
            line_end=45,
            confidence=0.88,
            confidence_kind="rule_based",
            safety_vetoed=False,
            veto_reason=None,
            metadata={"nesting_level": 3},
        )
        json_str = finding.model_dump_json()
        restored = Finding.model_validate_json(json_str)

        assert restored.finding_id == finding.finding_id
        assert restored.file_path == "src/utils.py"
        assert restored.symbol == "calc_sum"
        assert restored.pattern == "R-LOOP-NESTED"
        assert restored.severity == "high"
        assert restored.confidence == 0.88
        assert restored.metadata == {"nesting_level": 3}

    def test_candidate_round_trip(self) -> None:
        candidate = Candidate(
            candidate_id="c-12345",
            opportunity_id="opp-9999",
            candidate_code="def calc_sum(items):\n    return sum(items)",
            transformation="Replaced nested loop with builtin sum()",
            explanation="Builtin sum() runs at C-speed avoiding python bytecode overhead.",
            preconditions=["items is an iterable of numbers", "items is not None"],
            assumptions=["items contains finite elements"],
            expected_benefit="3.5x speedup and 40% energy reduction",
            risks=["Overflow if elements exceed platform integer bounds"],
            required_verification=["pytest tests/test_calc.py", "benchmark_energy()"],
            origin="llm",
            provider="groq",
            model="llama3-8b-8192",
            status="verified",
            value_kind=ValueKind.ESTIMATED,
        )
        data = candidate.model_dump()
        restored = Candidate.model_validate(data)

        assert restored.candidate_id == "c-12345"
        assert restored.opportunity_id == "opp-9999"
        assert restored.candidate_code == "def calc_sum(items):\n    return sum(items)"
        assert restored.transformation == "Replaced nested loop with builtin sum()"
        assert restored.origin == "llm"
        assert restored.provider == "groq"
        assert restored.model == "llama3-8b-8192"
        assert restored.status == "verified"
        assert restored.value_kind == ValueKind.ESTIMATED
        assert len(restored.preconditions) == 2
        assert len(restored.risks) == 1

    def test_detect_request_response_round_trip(self) -> None:
        features = CodeFeatureVector(
            file_path="service.py",
            symbol="handler",
            cyclomatic_complexity=12,
            loop_depth=3,
            has_nested_loops=True,
            repeated_calls_in_loop=True,
            large_alloc_in_loop=False,
            has_unsafe_eval=False,
            has_side_effects=False,
            loc=50,
            source_range=SourceRange(start_line=1, end_line=50),
        )
        req = DetectRequest(features=features)
        req_json = req.model_dump_json()
        req_restored = DetectRequest.model_validate_json(req_json)
        assert req_restored.features is not None
        assert req_restored.features.cyclomatic_complexity == 12

        finding = Finding(
            file_path="service.py",
            symbol="handler",
            pattern="R-LOOP-NESTED",
            message="Deeply nested loop",
            severity="high",
            line_start=1,
            line_end=50,
            confidence=0.92,
        )
        resp = DetectResponse(
            file_path="service.py",
            symbol="handler",
            pattern="R-LOOP-NESTED",
            is_opportunity=True,
            confidence=MetricValue(value=0.92, value_kind=ValueKind.PREDICTED),
            safety_vetoed=False,
            features=features,
            findings=[finding],
        )
        resp_json = resp.model_dump_json()
        resp_restored = DetectResponse.model_validate_json(resp_json)
        assert resp_restored.is_opportunity is True
        assert len(resp_restored.findings) == 1
        assert resp_restored.findings[0].pattern == "R-LOOP-NESTED"

    def test_generate_request_round_trip(self) -> None:
        req = GenerateRequest(
            opportunity_id="opp-gen-1",
            original_code="for x in items:\n    pass",
            language="python",
            pattern="R-LOOP-NESTED",
            provider="groq",
            model="llama3-8b-8192",
        )
        json_data = req.model_dump_json()
        restored = GenerateRequest.model_validate_json(json_data)
        assert restored.opportunity_id == "opp-gen-1"
        assert restored.provider == "groq"
        assert restored.model == "llama3-8b-8192"

    def test_rank_request_response_round_trip(self) -> None:
        cand_input = CandidateRankInput(
            candidate_id="c-rank-1",
            opportunity_id="o-rank-1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=MetricValue(value=2.0, value_kind=ValueKind.MEASURED),
            memory_reduction=MetricValue(value=0.2, value_kind=ValueKind.ESTIMATED),
            energy_saving=MetricValue(value=0.3, value_kind=ValueKind.ESTIMATED),
            quality_delta=MetricValue(value=0.1, value_kind=ValueKind.PREDICTED),
        )
        rank_req = RankRequest(candidates=[cand_input])
        req_json = rank_req.model_dump_json()
        assert len(RankRequest.model_validate_json(req_json).candidates) == 1

        ranked = RankedCandidate(
            candidate_id="c-rank-1",
            status="verified",
            evidence_tier="measured",
            score=MetricValue(value=0.85, value_kind=ValueKind.MEASURED),
            score_breakdown=ScoreBreakdown(
                runtime_speedup=MetricValue(value=2.0, value_kind=ValueKind.MEASURED),
                memory_reduction=MetricValue(value=0.2, value_kind=ValueKind.ESTIMATED),
                energy_saving=MetricValue(value=0.3, value_kind=ValueKind.ESTIMATED),
                quality_delta=MetricValue(value=0.1, value_kind=ValueKind.PREDICTED),
            ),
            rank=1,
        )
        rank_resp = RankResponse(ranked=[ranked])
        resp_json = rank_resp.model_dump_json()
        restored_resp = RankResponse.model_validate_json(resp_json)
        assert restored_resp.ranked[0].rank == 1
        assert restored_resp.ranked[0].score is not None
        assert restored_resp.ranked[0].score.value == 0.85

    def test_feedback_record_round_trip(self) -> None:
        record = FeedbackRecord(
            candidate_id="c-feed-1",
            opportunity_id="o-feed-1",
            decision="accept",
            consent=True,
            pattern="R-COMPLEXITY-HIGH",
            score=0.91,
            candidate_hash="a1b2c3d4e5f6",
            features_snapshot={"cyclomatic_complexity": 14},
            timestamp="2026-10-31T00:00:00Z",
        )
        data = record.model_dump()
        restored = FeedbackRecord.model_validate(data)
        assert restored.decision == "accept"
        assert restored.consent is True
        assert restored.candidate_hash == "a1b2c3d4e5f6"

    def test_error_response_round_trip(self) -> None:
        err = ErrorResponse(
            error="Bad Gateway",
            code="PROVIDER_CONNECTION_FAILED",
            message="Failed to connect to Groq endpoint",
            details={"retry_count": 2},
        )
        data = err.model_dump_json()
        restored = ErrorResponse.model_validate_json(data)
        assert restored.code == "PROVIDER_CONNECTION_FAILED"
        assert restored.details == {"retry_count": 2}

    def test_value_kind_enum_values(self) -> None:
        assert ValueKind.MEASURED.value == "measured"
        assert ValueKind.ESTIMATED.value == "estimated"
        assert ValueKind.PREDICTED.value == "predicted"
        assert ValueKind.UNAVAILABLE.value == "unavailable"


# ─────────────────────────────────────────────────────────────
#  2. Malformed Payload Rejection Tests
# ─────────────────────────────────────────────────────────────

class TestMalformedPayloadRejection:
    def test_candidate_invalid_origin_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            Candidate(
                candidate_code="pass",
                transformation="None",
                explanation="None",
                expected_benefit="None",
                origin="invalid_origin",  # type: ignore[arg-type] # Only 'demo_template' or 'llm' allowed
                provider="groq",
                model="llama3",
            )
        assert "origin" in str(exc_info.value)

    def test_candidate_missing_mandatory_fields_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            Candidate.model_validate({
                "origin": "llm",
                "provider": "groq",
                "model": "llama3",
            })  # Missing candidate_code, transformation, explanation, expected_benefit
        errors = str(exc_info.value)
        assert "candidate_code" in errors
        assert "transformation" in errors
        assert "explanation" in errors
        assert "expected_benefit" in errors

    def test_finding_invalid_types_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Finding(
                file_path="f.py",
                symbol="s",
                pattern="p",
                message="m",
                line_start="not-an-integer",  # type: ignore[arg-type]
                line_end=10,
                confidence=0.5,
            )

    def test_feedback_record_invalid_decision_rejected(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            FeedbackRecord(
                candidate_id="c1",
                opportunity_id="o1",
                decision="maybe_accept",  # type: ignore[arg-type] # Only 'accept' | 'reject'
            )
        assert "decision" in str(exc_info.value)

    def test_malformed_json_string_rejected(self) -> None:
        with pytest.raises(ValidationError):
            Finding.model_validate_json('{"file_path": "test.py", "unclosed')


# ─────────────────────────────────────────────────────────────
#  3. Strict-Schema Invariant Tests (Groq Structured Outputs)
# ─────────────────────────────────────────────────────────────

class TestStrictSchemaInvariants:
    def _assert_strict_schema_invariants(self, schema: dict[str, Any]) -> None:
        """Recursive helper verifying all Groq structured output rules."""
        # 1. No unsupported keywords anywhere
        unsupported = {
            "default", "minLength", "maxLength", "pattern", "minimum", "maximum",
            "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems",
            "maxItems", "uniqueItems",
        }
        found_unsupported = unsupported.intersection(schema.keys())
        assert not found_unsupported, f"Found unsupported keywords: {found_unsupported} in schema {schema}"

        # 2. If object, additionalProperties must be false, and required must contain every property
        if schema.get("type") == "object" or "properties" in schema:
            assert schema.get("additionalProperties") is False, (
                f"additionalProperties must be False in object schema: {schema}"
            )
            props = schema.get("properties", {})
            required = schema.get("required", [])
            assert set(required) == set(props.keys()), (
                f"required {required} does not exactly match properties {list(props.keys())}"
            )

            # Check each property schema recursively
            for prop_name, prop_schema in props.items():
                self._assert_strict_schema_invariants(prop_schema)

        # 3. If array, check items
        if "items" in schema and isinstance(schema["items"], dict):
            self._assert_strict_schema_invariants(schema["items"])

        # 4. Check definitions / $defs
        for def_key in ("$defs", "definitions"):
            if def_key in schema and isinstance(schema[def_key], dict):
                for def_name, def_schema in schema[def_key].items():
                    self._assert_strict_schema_invariants(def_schema)

        # 5. Check combinators
        for comb in ("anyOf", "allOf", "oneOf"):
            if comb in schema and isinstance(schema[comb], list):
                for branch in schema[comb]:
                    self._assert_strict_schema_invariants(branch)

    def test_candidate_strict_schema(self) -> None:
        schema = strict_json_schema(Candidate)
        self._assert_strict_schema_invariants(schema)

        # Check properties are all present and required
        props = schema["properties"]
        assert "candidate_code" in props
        assert "transformation" in props
        assert "explanation" in props
        assert "preconditions" in props
        assert "assumptions" in props
        assert "expected_benefit" in props
        assert "risks" in props
        assert "required_verification" in props
        assert "origin" in props
        assert "provider" in props
        assert "model" in props
        assert "status" in props

        # Verify optional field has null in type definition
        opp_id_prop = props["opportunity_id"]
        assert "null" in str(opp_id_prop)

        # Verify strict JSON serializability
        dumped = json.dumps(schema)
        assert len(dumped) > 0

    def test_finding_strict_schema(self) -> None:
        schema = strict_json_schema(Finding)
        self._assert_strict_schema_invariants(schema)
        props = schema["properties"]
        assert "pattern" in props
        assert "confidence" in props
        assert "line_start" in props
        assert "safety_vetoed" in props

    def test_detect_response_strict_schema(self) -> None:
        schema = strict_json_schema(DetectResponse)
        self._assert_strict_schema_invariants(schema)

    def test_feedback_record_strict_schema(self) -> None:
        schema = strict_json_schema(FeedbackRecord)
        self._assert_strict_schema_invariants(schema)

    def test_error_response_strict_schema(self) -> None:
        schema = strict_json_schema(ErrorResponse)
        self._assert_strict_schema_invariants(schema)

    def test_strict_schema_from_dict(self) -> None:
        raw_dict = {
            "type": "object",
            "properties": {
                "name": {"type": "string", "minLength": 3, "default": "anon"},
                "age": {"type": "integer", "minimum": 0},
            },
            "required": ["name"],
        }
        strict = strict_json_schema(raw_dict)
        self._assert_strict_schema_invariants(strict)
        assert strict["additionalProperties"] is False
        assert set(strict["required"]) == {"name", "age"}
        assert "default" not in strict["properties"]["name"]
        assert "minLength" not in strict["properties"]["name"]
        assert "minimum" not in strict["properties"]["age"]
        # age was optional, so it must allow null
        assert "null" in str(strict["properties"]["age"])
