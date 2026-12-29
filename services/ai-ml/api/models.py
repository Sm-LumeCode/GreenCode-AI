"""
GreenCode AI – Pydantic v2 API Data Models and Schemas.

Defines schemas for:
- ValueKind (enum)
- Finding
- DetectRequest / DetectResponse
- GenerateRequest / Candidate / CandidateResponse
- RankRequest / RankResponse
- FeedbackRecord / FeedbackRequest / FeedbackResponse
- ErrorResponse
- strict_json_schema(model): Groq structured-output compatible schema converter.
"""
from __future__ import annotations

import copy
from enum import Enum
from typing import Annotated, Any, Literal, Optional, Union
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


# ─────────────────────────────────────────────────────────────
#  Enums & Primitives
# ─────────────────────────────────────────────────────────────

class ValueKind(str, Enum):
    """Provenance indicator for numeric metrics."""
    MEASURED = "measured"
    ESTIMATED = "estimated"
    PREDICTED = "predicted"
    UNAVAILABLE = "unavailable"


ValueKindType = Union[ValueKind, Literal["measured", "estimated", "predicted", "unavailable"]]
ConfidenceKind = Literal["rule_based", "predicted"]
ProviderName = Literal["demo", "groq", "ollama"]
CandidateOrigin = Literal["demo_template", "llm"]
CandidateStatus = Union[Literal["draft", "verified", "unverified", "vetoed", "rejected", "ok"], str]
EvidenceTier = Literal["measured", "estimated", "demo_only", "none"]
DecisionKind = Literal["accept", "reject"]


class MetricValue(BaseModel):
    """A single numeric measurement tagged with its measurement provenance."""
    model_config = ConfigDict(use_enum_values=True)

    value: float
    value_kind: ValueKindType = ValueKind.UNAVAILABLE


# ─────────────────────────────────────────────────────────────
#  Code Features & AST Structures
# ─────────────────────────────────────────────────────────────

class SourceRange(BaseModel):
    start_line: int
    end_line: int


class CodeFeatureVector(BaseModel):
    """AST features extracted by code analysis engines."""
    file_path: str
    symbol: str
    language: str = "python"
    cyclomatic_complexity: Annotated[int, Field(ge=0)]
    loop_depth: Annotated[int, Field(ge=0)]
    has_nested_loops: bool = False
    repeated_calls_in_loop: bool = False
    large_alloc_in_loop: bool = False
    has_unsafe_eval: bool = False
    has_side_effects: bool = False
    loc: Annotated[int, Field(ge=0)] = 0
    source_range: Optional[SourceRange] = None


# ─────────────────────────────────────────────────────────────
#  Opportunity Finding
# ─────────────────────────────────────────────────────────────

class Finding(BaseModel):
    """An inefficiency opportunity identified by the detector."""
    finding_id: str = Field(default_factory=lambda: str(uuid4()))
    file_path: str
    symbol: str
    pattern: str
    message: str
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    line_start: int
    line_end: int
    confidence: float
    confidence_kind: ConfidenceKind = "rule_based"
    safety_vetoed: bool = False
    veto_reason: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


# ─────────────────────────────────────────────────────────────
#  POST /detect
# ─────────────────────────────────────────────────────────────

class DetectRequest(BaseModel):
    """Request payload for opportunity detection."""
    features: Optional[CodeFeatureVector] = None
    code: Optional[str] = None
    file_path: Optional[str] = None
    symbol: Optional[str] = None
    language: str = "python"


class DetectResponse(BaseModel):
    """Response payload from opportunity detection."""
    model_config = ConfigDict(use_enum_values=True)

    service_version: str = "0.1.0"
    opportunity_id: str = Field(default_factory=lambda: str(uuid4()))
    file_path: str
    symbol: str
    pattern: Optional[str] = None
    is_opportunity: bool
    confidence: MetricValue
    confidence_kind: ConfidenceKind = "rule_based"
    safety_vetoed: bool = False
    veto_reason: Optional[str] = None
    features: Optional[CodeFeatureVector] = None
    findings: list[Finding] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────
#  POST /generate & Candidate Patches
# ─────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    """Request payload for LLM candidate generation."""
    opportunity_id: str
    original_code: str
    language: str = "python"
    pattern: str
    pattern_version: Optional[str] = None
    contract_version: Optional[str] = None
    provider: Optional[ProviderName] = None
    model: Optional[str] = None
    category: Optional[str] = None
    target_start_line: Optional[int] = Field(default=None, ge=1)
    target_end_line: Optional[int] = Field(default=None, ge=1)


class Candidate(BaseModel):
    """
    Rich candidate patch representation for optimization recommendations.
    Enforces strict fields including risks, preconditions, and verification requirements.
    """
    model_config = ConfigDict(use_enum_values=True)

    candidate_id: str = Field(default_factory=lambda: str(uuid4()))
    opportunity_id: Optional[str] = None
    candidate_code: str
    transformation: str
    explanation: str
    preconditions: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    expected_benefit: str
    risks: list[str] = Field(default_factory=list)
    required_verification: list[str] = Field(default_factory=list)
    origin: CandidateOrigin
    provider: str
    model: str
    status: CandidateStatus = "draft"
    value_kind: ValueKindType = ValueKind.UNAVAILABLE
    refusal: Optional[str] = None


class CandidateResponse(BaseModel):
    """API response model for backward-compatible candidate generation."""
    model_config = ConfigDict(use_enum_values=True)

    service_version: str = "0.1.0"
    candidate_id: str = Field(default_factory=lambda: str(uuid4()))
    opportunity_id: str
    optimized_code: str
    explanation: str
    origin: str
    provider: str
    label: Optional[str] = None
    value_kind: ValueKindType = ValueKind.UNAVAILABLE
    status: str = "ok"
    refusal: Optional[str] = None
    pattern_id: Optional[str] = None
    pattern_version: Optional[str] = None
    contract_version: Optional[str] = None
    prompt_version: Optional[str] = None
    retrieved_example_ids: list[str] = Field(default_factory=list)
    candidate_sha256: Optional[str] = None
    verification_status: str = "pending_canonical_verification"


# ─────────────────────────────────────────────────────────────
#  POST /rank
# ─────────────────────────────────────────────────────────────

class CandidateRankInput(BaseModel):
    """Input metric bundle for ranking a verified candidate."""
    model_config = ConfigDict(use_enum_values=True)

    candidate_id: str
    opportunity_id: str
    safety_vetoed: bool = False
    verification_passed: Optional[bool] = None
    runtime_speedup: Optional[MetricValue] = None
    memory_reduction: Optional[MetricValue] = None
    energy_saving: Optional[MetricValue] = None
    quality_delta: Optional[MetricValue] = None
    risk_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    complexity_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ScoreBreakdown(BaseModel):
    """Detailed weighted component scores."""
    model_config = ConfigDict(use_enum_values=True)

    runtime_speedup: MetricValue
    memory_reduction: MetricValue
    energy_saving: MetricValue
    quality_delta: MetricValue


class RankedCandidate(BaseModel):
    """Scored and ranked candidate result."""
    model_config = ConfigDict(use_enum_values=True)

    candidate_id: str
    status: str
    evidence_tier: EvidenceTier
    score: Optional[MetricValue] = None
    score_breakdown: Optional[ScoreBreakdown] = None
    rank: Optional[int] = None
    explanation: str = ""


class RankRequest(BaseModel):
    """Request payload containing candidate metrics to rank."""
    candidates: list[CandidateRankInput] = Field(default_factory=list)


class RankResponse(BaseModel):
    """Response payload containing ranked candidates."""
    model_config = ConfigDict(use_enum_values=True)

    service_version: str = "0.1.0"
    ranked: list[RankedCandidate] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────
#  POST /feedback & Storage
# ─────────────────────────────────────────────────────────────

class FeedbackRecord(BaseModel):
    """Opt-in record logging developer decisions on candidates."""
    record_id: str = Field(default_factory=lambda: str(uuid4()))
    candidate_id: str
    opportunity_id: str
    decision: DecisionKind
    consent: bool = True
    pattern: Optional[str] = None
    score: Optional[float] = None
    candidate_hash: Optional[str] = None
    features_snapshot: Optional[dict[str, Any]] = None
    timestamp: Optional[str] = None


class FeedbackRequest(BaseModel):
    """Feedback request received from client extensions."""
    model_config = ConfigDict(extra="forbid")
    candidate_id: str
    opportunity_id: str
    decision: DecisionKind
    consent: bool = False
    pattern: Optional[str] = None
    score: Optional[float] = None
    features_snapshot: Optional[dict[str, Any]] = None
    code_region_hash: Optional[str] = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$")


class FeedbackResponse(BaseModel):
    """Feedback logging acknowledgement."""
    service_version: str = "0.1.0"
    logged: bool
    message: str


# ─────────────────────────────────────────────────────────────
#  Health & Errors
# ─────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """System health and mode status."""
    service_version: str = "0.1.0"
    status: Literal["ok"]
    mode: Literal["mock", "live"]
    ml_model_loaded: bool
    providers: Optional[dict[str, str]] = None
    model_version: Optional[str] = None
    calibration_version: Optional[str] = None
    ml_adopted: Optional[bool] = False


class ErrorResponse(BaseModel):
    """Standardized API error response."""
    error: str
    code: Optional[str] = None
    message: str
    details: Optional[dict[str, Any]] = None


# ─────────────────────────────────────────────────────────────
#  Groq Structured Outputs: Strict JSON Schema Converter
# ─────────────────────────────────────────────────────────────

UNSUPPORTED_KEYWORDS: set[str] = {
    "default",
    "minLength",
    "maxLength",
    "pattern",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "minItems",
    "maxItems",
    "uniqueItems",
}


def strict_json_schema(model: Any) -> dict[str, Any]:
    """
    Converts a Pydantic model's JSON Schema into the strict form required by
    Groq and OpenAI structured outputs:
      1. Every property is explicitly listed in `required`.
      2. `additionalProperties: false` is enforced on every object schema.
      3. Optional / nullable fields are converted to `type: [x, 'null']`.
      4. Unsupported validation keywords (default, pattern, ranges, lengths) are stripped.

    Args:
        model: A Pydantic BaseModel class, instance, or schema dict.

    Returns:
        dict: Strict JSON Schema conforming to Groq structured output specifications.
    """
    if hasattr(model, "model_json_schema"):
        raw_schema = model.model_json_schema()
    elif isinstance(model, dict):
        raw_schema = copy.deepcopy(model)
    else:
        raise TypeError("Expected a Pydantic model class, instance, or dictionary schema")

    def _transform(node: Any) -> Any:
        if not isinstance(node, dict):
            return node

        # Strip unsupported keywords
        for kw in UNSUPPORTED_KEYWORDS:
            node.pop(kw, None)

        # Process object schemas
        if node.get("type") == "object" or "properties" in node:
            node["type"] = "object"
            node["additionalProperties"] = False

            props = node.get("properties", {})
            orig_required = set(node.get("required", []))
            # In strict mode, EVERY property in properties must be in required
            node["required"] = list(props.keys())

            for prop_name, prop_schema in list(props.items()):
                is_optional = (prop_name not in orig_required)
                transformed_prop = _transform(prop_schema)

                # Collapse anyOf with single concrete type + null into [type, 'null']
                if "anyOf" in transformed_prop and isinstance(transformed_prop["anyOf"], list):
                    branches = transformed_prop["anyOf"]
                    concrete_types = [
                        b["type"] for b in branches
                        if isinstance(b, dict) and "type" in b and b["type"] != "null"
                    ]
                    has_null = any(
                        isinstance(b, dict) and b.get("type") == "null"
                        for b in branches
                    )
                    other_branches = [
                        b for b in branches
                        if not (isinstance(b, dict) and "type" in b)
                    ]

                    if has_null and len(concrete_types) == 1 and not other_branches:
                        transformed_prop.pop("anyOf")
                        transformed_prop["type"] = [concrete_types[0], "null"]
                    elif is_optional and not has_null:
                        transformed_prop["anyOf"].append({"type": "null"})

                elif is_optional:
                    t = transformed_prop.get("type")
                    if isinstance(t, str) and t != "null":
                        transformed_prop["type"] = [t, "null"]
                    elif isinstance(t, list) and "null" not in t:
                        transformed_prop["type"] = t + ["null"]
                    elif "$ref" in transformed_prop:
                        ref = transformed_prop.pop("$ref")
                        transformed_prop["anyOf"] = [{"$ref": ref}, {"type": "null"}]

                props[prop_name] = transformed_prop

        # Process array items
        if "items" in node:
            if isinstance(node["items"], dict):
                node["items"] = _transform(node["items"])
            elif isinstance(node["items"], list):
                node["items"] = [_transform(it) for it in node["items"]]

        # Process definitions / $defs
        for def_key in ("$defs", "definitions"):
            if def_key in node and isinstance(node[def_key], dict):
                for def_name, def_schema in node[def_key].items():
                    node[def_key][def_name] = _transform(def_schema)

        # Process combinators (anyOf, allOf, oneOf)
        for combinator in ("anyOf", "allOf", "oneOf"):
            if combinator in node and isinstance(node[combinator], list):
                node[combinator] = [_transform(branch) for branch in node[combinator]]

        return node

    result = _transform(copy.deepcopy(raw_schema))
    if not isinstance(result, dict):
        raise TypeError("Transformed schema must be a dictionary")
    return result
