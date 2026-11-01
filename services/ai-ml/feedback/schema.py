"""
Feedback Schema v1.

Versioned schema definition for developer feedback events.
Complies with privacy invariants:
- Raw code is NEVER stored unless explicit raw_code consent is given.
- Default consent is False (opt-in only).
- Stable SHA-256 hash used for code regions.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


DecisionType = Literal["accepted", "rejected", "stale"]


class CandidateFeedbackInfo(BaseModel):
    """Origin and model details for the candidate."""
    origin: str = Field(description="Origin category, e.g. 'llm', 'demo_template'")
    provider: str = Field(description="Provider name, e.g. 'groq', 'ollama', 'demo'")
    model: str = Field(description="Model identifier, e.g. 'llama3-8b-8192'")
    transformation: str = Field(description="Optimization transformation, e.g. 'list_to_set'")


class EnergyFeedbackInfo(BaseModel):
    """Energy estimation or measurement accompanying candidate."""
    value: float = Field(default=0.0, description="Energy delta in joules or ratio")
    unit: str = Field(default="J", description="Unit of measurement")
    value_kind: str = Field(
        default="estimated",
        description="'measured', 'estimated', 'predicted', or 'unavailable'"
    )


class ConsentFlags(BaseModel):
    """Explicit developer consent controls."""
    telemetry: bool = Field(default=False, description="Consent to log anonymized telemetry")
    raw_code: bool = Field(default=False, description="Consent to store raw source code snippet")


class FeedbackEventV1(BaseModel):
    """
    Schema v1 for feedback events logged to JSONL.
    """
    schema_version: str = Field(default="1.0", description="Schema version identifier")
    event_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique event identifier")
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO-8601 UTC timestamp"
    )
    finding_id: str = Field(description="Finding / opportunity identifier")
    language: str = Field(default="python", description="Target programming language")
    category: str = Field(default="efficiency", description="Finding category")
    rule_id: str = Field(default="PY-MEM-001", description="Detector / linter rule ID")
    code_region_hash: str = Field(description="SHA-256 hash of original code snippet")
    raw_code: Optional[str] = Field(
        default=None,
        description="Raw code snippet (ONLY permitted when consent.raw_code is True)"
    )
    features: dict[str, Any] = Field(default_factory=dict, description="Anonymized feature vector snapshot")
    scores: dict[str, Any] = Field(default_factory=dict, description="Calculated scores and ranking weights")
    candidate: CandidateFeedbackInfo = Field(description="Candidate origin and transformation details")
    verification: dict[str, Any] = Field(default_factory=dict, description="Verification outcome")
    benchmark: dict[str, Any] = Field(default_factory=dict, description="Empirical benchmark results")
    energy: EnergyFeedbackInfo = Field(default_factory=EnergyFeedbackInfo, description="Energy savings")
    decision: DecisionType = Field(description="'accepted', 'rejected', or 'stale'")
    reject_reason: Optional[str] = Field(default=None, description="Reason if rejected")
    consent: ConsentFlags = Field(default_factory=ConsentFlags, description="User consent flags")

    @model_validator(mode="after")
    def enforce_privacy_rules(self) -> FeedbackEventV1:
        # Strip raw code unconditionally if raw_code consent is not True
        if not self.consent.raw_code and self.raw_code is not None:
            self.raw_code = None
        return self


def compute_code_hash(code: str) -> str:
    """Deterministic, stable SHA-256 hash of code snippet."""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()

