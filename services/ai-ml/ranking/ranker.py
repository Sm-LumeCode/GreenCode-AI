"""Compatibility adapter exposing the canonical ``CandidateScorer`` as API ranker."""
from __future__ import annotations

from app.config import Settings
from app.schemas.models import (
    CandidateRankInput,
    MetricValue,
    RankResponse,
    RankedCandidate,
    ScoreBreakdown,
    ValueKind,
)
from ranking.scoring import CandidateScorer, ScoringResult


class CandidateRanker:
    """Stable API interface backed by the single scoring implementation."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._scorer = CandidateScorer()

    def rank(self, candidates: list[CandidateRankInput]) -> RankResponse:
        evaluated = [(candidate, self._scorer.score_candidate(candidate)) for candidate in candidates]
        eligible = [(c, r) for c, r in evaluated if r.eligible and r.score is not None]
        ineligible = [(c, r) for c, r in evaluated if not r.eligible or r.score is None]
        eligible.sort(key=lambda pair: (-(pair[1].score if pair[1].score is not None else 0.0), -_tier_value(pair[1].tier), pair[0].candidate_id))
        ineligible.sort(key=lambda pair: (pair[1].ineligibility_reason or "", pair[0].candidate_id))

        results: list[RankedCandidate] = []
        for rank, (candidate, scored) in enumerate(eligible, start=1):
            assert scored.score is not None
            source_metrics = [
                metric for metric in (
                    candidate.runtime_speedup,
                    candidate.memory_reduction,
                    candidate.energy_saving,
                    # The scorer's utility formula consumes only predicted quality.
                    candidate.quality_delta if candidate.quality_delta is not None and str(candidate.quality_delta.value_kind) == "predicted" else None,
                )
                if metric is not None and str(metric.value_kind) in ("measured", "estimated", "predicted")
            ]
            score_kind = _weakest_kind(source_metrics)
            results.append(RankedCandidate(
                candidate_id=candidate.candidate_id,
                status="verified",
                evidence_tier=scored.tier,
                score=MetricValue(value=scored.score, value_kind=score_kind),
                score_breakdown=ScoreBreakdown(
                    runtime_speedup=candidate.runtime_speedup or _unavailable(),
                    memory_reduction=candidate.memory_reduction or _unavailable(),
                    energy_saving=candidate.energy_saving or _unavailable(),
                    quality_delta=candidate.quality_delta or _unavailable(),
                ),
                rank=rank,
                explanation=_explanation(scored),
            ))

        for candidate, scored in ineligible:
            reason = scored.ineligibility_reason or "ineligible"
            status = "vetoed" if reason == "safety_vetoed" else "unverified" if reason == "unverified" else "not_recommended"
            results.append(RankedCandidate(
                candidate_id=candidate.candidate_id,
                status=status,
                evidence_tier=scored.tier,
                score=None,
                score_breakdown=None,
                rank=None,
                explanation=reason.replace("_", " "),
            ))
        return RankResponse(service_version=self._settings.service_version, ranked=results)


def _unavailable() -> MetricValue:
    return MetricValue(value=0.0, value_kind="unavailable")


def _tier_value(tier: str) -> int:
    return {"measured": 3, "estimated": 2, "demo_only": 1, "none": 0}.get(str(tier), 0)


def _weakest_kind(metrics: list[MetricValue]) -> ValueKind:
    if not metrics:
        return ValueKind.UNAVAILABLE
    priority = {"measured": 0, "estimated": 1, "predicted": 2, "unavailable": 3}
    kind = max(metrics, key=lambda metric: priority.get(str(metric.value_kind), 3)).value_kind
    return ValueKind(str(kind))


def _explanation(result: ScoringResult) -> str:
    # Keep the public explanation concise and grounded in the returned score components.
    score = result.score
    utility = result.utility
    risk = result.risk_penalty
    complexity = result.complexity_penalty
    if score is None:
        return result.ineligibility_reason or "No eligible score."
    return (
        f"Score {score:.3f} from normalized utility {utility:.3f}; "
        f"risk penalty {risk:.3f}, complexity penalty {complexity:.3f}."
    )
