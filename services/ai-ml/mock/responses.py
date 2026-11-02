"""
Mock responses — fixed, correctly-shaped sample data.

Used when GREENCODE_MODE=mock so Member 3 can integrate
against a running server today without any LLM keys.

HARD RULE: every value here is labelled with its value_kind.
No fabricated numeric claims are presented as 'measured'.
"""
from __future__ import annotations

from app.schemas.models import (
    CandidateResponse,
    CandidateRankInput,
    DetectResponse,
    EvidenceTier,
    FeedbackResponse,
    HealthResponse,
    MetricValue,
    RankResponse,
    RankedCandidate,
    ScoreBreakdown,
    CodeFeatureVector,
    SourceRange,
)

SERVICE_VERSION = "0.1.0"

# ─────────────────────────────────────────────────────────────
#  Fixed UUIDs used consistently across mock responses
# ─────────────────────────────────────────────────────────────
MOCK_OPPORTUNITY_ID = "00000000-0000-0000-0000-000000000001"
MOCK_CANDIDATE_ID = "00000000-0000-0000-0000-000000000002"

_MOCK_FEATURES = CodeFeatureVector(
    file_path="src/example.py",
    symbol="process_batch",
    language="python",
    cyclomatic_complexity=12,
    loop_depth=3,
    has_nested_loops=True,
    repeated_calls_in_loop=True,
    large_alloc_in_loop=False,
    has_unsafe_eval=False,
    has_side_effects=False,
    loc=45,
    source_range=SourceRange(start_line=10, end_line=55),
)


def mock_detect(features: CodeFeatureVector | None = None) -> DetectResponse:
    """Return a fixed detect response shaped exactly per the real schema."""
    return DetectResponse(
        service_version=SERVICE_VERSION,
        opportunity_id=MOCK_OPPORTUNITY_ID,
        file_path=(features.file_path if features else _MOCK_FEATURES.file_path),
        symbol=(features.symbol if features else _MOCK_FEATURES.symbol),
        pattern="R-LOOP-NESTED",
        is_opportunity=True,
        confidence=MetricValue(value=0.92, value_kind="predicted"),
        confidence_kind="rule_based",
        safety_vetoed=False,
        veto_reason=None,
        features=(features or _MOCK_FEATURES),
    )


def mock_generate(opportunity_id: str, provider: str = "demo") -> CandidateResponse:
    """Return a fixed candidate — origin/provider set by our code, not the model."""
    return CandidateResponse(
        service_version=SERVICE_VERSION,
        candidate_id=MOCK_CANDIDATE_ID,
        opportunity_id=opportunity_id or MOCK_OPPORTUNITY_ID,
        optimized_code=(
            "def process_batch(items: list) -> list:\n"
            "    # Vectorised: single-pass list comprehension replaces nested loop\n"
            "    return [transform(item) for item in items if predicate(item)]\n"
        ),
        explanation=(
            "Replaced nested loop with a single-pass list comprehension. "
            "Eliminates O(n²) iteration and reduces repeated attribute lookups."
        ),
        # origin and provider are ALWAYS set here, never from model output
        origin="demo",
        provider="demo",
        label="Demo Candidate",
        value_kind="unavailable",   # metrics are unavailable before benchmarking
    )


def mock_rank(candidates: list[CandidateRankInput] | None = None) -> RankResponse:
    """Return a fixed ranking result for the mock candidate."""
    ranked = RankedCandidate(
        candidate_id=MOCK_CANDIDATE_ID,
        status="verified",
        evidence_tier="estimated",
        score=MetricValue(value=0.74, value_kind="estimated"),
        score_breakdown=ScoreBreakdown(
            runtime_speedup=MetricValue(value=1.8, value_kind="estimated"),
            memory_reduction=MetricValue(value=0.12, value_kind="estimated"),
            energy_saving=MetricValue(value=0.09, value_kind="estimated"),
            quality_delta=MetricValue(value=0.03, value_kind="predicted"),
        ),
        rank=1,
    )
    return RankResponse(service_version=SERVICE_VERSION, ranked=[ranked])


def mock_feedback() -> FeedbackResponse:
    return FeedbackResponse(
        service_version=SERVICE_VERSION,
        logged=False,
        message="Mock mode: feedback acknowledged but not persisted.",
    )


def mock_health(ml_model_loaded: bool = False) -> HealthResponse:
    return HealthResponse(
        service_version=SERVICE_VERSION,
        status="ok",
        mode="mock",
        ml_model_loaded=ml_model_loaded,
    )
