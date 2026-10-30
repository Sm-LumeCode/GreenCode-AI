"""
Pydantic v2 schemas for all API request / response models.

Hard rules enforced here:
- Every numeric result field carries a `value_kind` tag.
- `candidate.origin` and `candidate.provider` are never accepted from clients.
- `service_version` appears on every response.
"""
from __future__ import annotations

from typing import Annotated, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────
#  Shared primitives
# ─────────────────────────────────────────────────────────────

ValueKind = Literal["measured", "estimated", "predicted", "unavailable"]
ConfidenceKind = Literal["rule_based", "predicted"]
ProviderName = Literal["demo", "groq", "ollama"]
CandidateStatus = Literal["verified", "unverified", "vetoed"]
EvidenceTier = Literal["measured", "estimated", "demo_only", "none"]
DecisionKind = Literal["accept", "reject"]


class MetricValue(BaseModel):
    """A single numeric measurement with mandatory provenance tag."""

    value: float
    value_kind: ValueKind


# ─────────────────────────────────────────────────────────────
#  Feature vector (produced by Member 2's code-analysis service)
# ─────────────────────────────────────────────────────────────

class SourceRange(BaseModel):
    start_line: int
    end_line: int


class CodeFeatureVector(BaseModel):
    """AST features extracted by Member 2 and forwarded to the detector."""

    file_path: str
    symbol: str
    language: str = "python"
    cyclomatic_complexity: Annotated[int, Field(ge=0)]
    loop_depth: Annotated[int, Field(ge=0)]
    has_nested_loops: bool
    repeated_calls_in_loop: bool
    large_alloc_in_loop: bool
    has_unsafe_eval: bool
    has_side_effects: bool
    loc: Annotated[int, Field(ge=0)]
    source_range: SourceRange


# ─────────────────────────────────────────────────────────────
#  POST /detect
# ─────────────────────────────────────────────────────────────

class DetectRequest(BaseModel):
    features: CodeFeatureVector


class DetectResponse(BaseModel):
    service_version: str
    opportunity_id: str = Field(default_factory=lambda: str(uuid4()))
    file_path: str
    symbol: str
    pattern: Optional[str]
    is_opportunity: bool
    confidence: MetricValue          # value_kind: rule_based → "predicted"; model → "predicted"
    confidence_kind: ConfidenceKind
    safety_vetoed: bool
    veto_reason: Optional[str] = None
    features: CodeFeatureVector


# ─────────────────────────────────────────────────────────────
#  POST /generate
# ─────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    opportunity_id: str
    original_code: str
    language: str = "python"
    pattern: str
    provider: ProviderName = "demo"


class CandidateResponse(BaseModel):
    service_version: str
    candidate_id: str = Field(default_factory=lambda: str(uuid4()))
    opportunity_id: str
    optimized_code: str
    explanation: str
    # origin and provider are ALWAYS set by our code, never from model output
    origin: str
    provider: str
    label: Optional[str] = None      # "Demo Candidate" when origin == "demo"
    value_kind: ValueKind = "unavailable"


# ─────────────────────────────────────────────────────────────
#  POST /rank
# ─────────────────────────────────────────────────────────────

class CandidateRankInput(BaseModel):
    candidate_id: str
    opportunity_id: str
    safety_vetoed: bool = False
    verification_passed: Optional[bool] = None
    # Metric values supplied by Member 2's benchmark / energy service
    runtime_speedup: Optional[MetricValue] = None
    memory_reduction: Optional[MetricValue] = None
    energy_saving: Optional[MetricValue] = None
    quality_delta: Optional[MetricValue] = None


class ScoreBreakdown(BaseModel):
    runtime_speedup: MetricValue
    memory_reduction: MetricValue
    energy_saving: MetricValue
    quality_delta: MetricValue


class RankedCandidate(BaseModel):
    candidate_id: str
    status: CandidateStatus
    evidence_tier: EvidenceTier
    score: Optional[MetricValue] = None   # None when vetoed / unverified
    score_breakdown: Optional[ScoreBreakdown] = None
    rank: Optional[int] = None            # None when not rankable


class RankRequest(BaseModel):
    candidates: list[CandidateRankInput]


class RankResponse(BaseModel):
    service_version: str
    ranked: list[RankedCandidate]


# ─────────────────────────────────────────────────────────────
#  POST /feedback
# ─────────────────────────────────────────────────────────────

class FeedbackRequest(BaseModel):
    candidate_id: str
    opportunity_id: str
    decision: DecisionKind
    consent: bool = False               # opt-in; nothing logged if False
    pattern: Optional[str] = None
    score: Optional[float] = None
    # anonymised feature snapshot (no raw source)
    features_snapshot: Optional[dict] = None  # type: ignore[type-arg]


class FeedbackResponse(BaseModel):
    service_version: str
    logged: bool
    message: str


# ─────────────────────────────────────────────────────────────
#  GET /health
# ─────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    service_version: str
    status: Literal["ok"]
    mode: Literal["mock", "live"]
    ml_model_loaded: bool
