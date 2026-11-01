"""
Feedback Schema v1.

Versioned schema definition for developer feedback events.
Complies with privacy invariants:
- Raw code is NEVER stored, regardless of consent.
- Default consent is False (opt-in only).
- Stable SHA-256 hash used for code regions.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
import math
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


DecisionType = Literal["accepted", "rejected", "stale"]


class CandidateFeedbackInfo(BaseModel):
    """Origin and model details for the candidate."""
    model_config = {"extra": "forbid"}
    origin: Literal["llm", "demo_template", "client_recorded"]
    provider: Literal["groq", "ollama", "demo", "unknown"]
    model: Literal["llama3-8b-8192", "codellama", "template-v1", "unknown"]
    transformation: Literal["list_to_set", "unknown"]


class EnergyFeedbackInfo(BaseModel):
    """Energy estimation or measurement accompanying candidate."""
    model_config = {"extra": "forbid"}
    value: float = Field(default=0.0, ge=-1_000_000_000, le=1_000_000_000)
    unit: Literal["J", "ratio", "unknown"] = "J"
    value_kind: Literal["measured", "estimated", "predicted", "unavailable"] = "estimated"


class ConsentFlags(BaseModel):
    """Explicit developer consent controls."""
    model_config = {"extra": "forbid"}
    telemetry: bool = Field(default=False, description="Consent to log anonymized telemetry")
    raw_code: bool = Field(default=False, description="Deprecated; raw code is never persisted")


class FeedbackEventV1(BaseModel):
    """
    Schema v1 for feedback events logged to JSONL.
    """
    model_config = {"extra": "forbid"}
    schema_version: Literal["1.0"] = "1.0"
    event_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique event identifier")
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO-8601 UTC timestamp"
    )
    finding_id: str = Field(pattern=r"^[0-9a-f]{64}$", description="Hashed finding identifier")
    language: Literal["python"] = "python"
    category: Literal["efficiency"] = "efficiency"
    rule_id: Literal["PY-MEM-001"] = "PY-MEM-001"
    code_region_hash: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    raw_code: Optional[str] = Field(
        default=None,
        description="Deprecated input; always discarded and never serialized"
    )
    features: dict[str, bool | int | float] = Field(default_factory=dict)
    scores: dict[str, bool | int | float] = Field(default_factory=dict)
    candidate: CandidateFeedbackInfo = Field(description="Candidate origin and transformation details")
    verification: dict[str, bool | int | float | str] = Field(default_factory=dict)
    benchmark: dict[str, bool | int | float | str] = Field(default_factory=dict)
    energy: EnergyFeedbackInfo = Field(default_factory=EnergyFeedbackInfo, description="Energy savings")
    decision: DecisionType = Field(description="'accepted', 'rejected', or 'stale'")
    reject_reason: Optional[Literal["unsafe", "test_failure", "not_useful", "stale", "other"]] = None
    consent: ConsentFlags = Field(default_factory=ConsentFlags, description="User consent flags")

    @model_validator(mode="before")
    @classmethod
    def validate_privacy_payload(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        # Compatibility input is accepted but discarded irrespective of consent.
        data = dict(data)
        data["raw_code"] = None
        allowlists = {
            "features": {"loop_depth", "cyclomatic_complexity", "nesting_depth", "iteration_count_estimate", "container_size_estimate", "has_membership_test", "complexity"},
            "scores": {"score", "rank", "opportunity_score", "confidence"},
            "verification": {"passed", "tests_run", "duration_ms", "status"},
            "benchmark": {"speedup", "runtime_speedup", "median_runtime_ns", "baseline_runtime_ns", "candidate_runtime_ns", "samples", "ci_lower", "ci_upper", "measured", "value_kind"},
        }
        string_values = {"status": {"passed", "failed", "not_run", "verified", "unverified"}, "value_kind": {"measured", "estimated", "predicted", "unavailable"}}
        for field_name, allowed in allowlists.items():
            values = data.get(field_name, {})
            if not isinstance(values, dict) or len(values) > 16:
                raise ValueError(f"{field_name} must be a bounded flat object")
            unknown = set(values) - allowed
            if unknown:
                raise ValueError(f"unsupported {field_name} field")
            for key, value in values.items():
                if isinstance(value, str):
                    if key not in string_values or value not in string_values[key]:
                        raise ValueError(f"unsupported {field_name} scalar")
                elif not isinstance(value, (bool, int, float)):
                    raise ValueError(f"{field_name} values must be scalar")
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    if not math.isfinite(value) or abs(value) > 1_000_000_000:
                        raise ValueError(f"{field_name} numeric value out of bounds")
        return data

    @model_validator(mode="after")
    def enforce_privacy_rules(self) -> FeedbackEventV1:
        self.raw_code = None
        return self


def compute_code_hash(code: str) -> str:
    """Deterministic, stable SHA-256 hash of code snippet."""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()

