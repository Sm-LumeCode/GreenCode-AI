"""
Candidate Ranker — three-gate pipeline.

Gate 1: Safety veto check         → vetoed  → rank=None
Gate 2: Verification gate          → unverified → rank=None
Gate 3: Evidence tier + weighted score → rank assigned

Score formula (transparent, no ML):
  score = w_runtime  * runtime_speedup_ratio   (value_kind: measured)
        + w_memory   * memory_reduction_ratio   (value_kind: measured | estimated)
        + w_energy   * energy_saving_ratio      (value_kind: estimated)
        + w_quality  * code_quality_delta       (value_kind: predicted)

Weights are read from config; must sum to approximately 1.0.
All contributing metrics retain their individual value_kind tags.
"""
from __future__ import annotations

from app.config import Settings
from app.schemas.models import (
    CandidateRankInput,
    EvidenceTier,
    MetricValue,
    RankResponse,
    RankedCandidate,
    ScoreBreakdown,
    ValueKind,
)

_UNAVAILABLE = MetricValue(value=0.0, value_kind="unavailable")


class CandidateRanker:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._w_runtime = settings.ranker_weight_runtime
        self._w_memory = settings.ranker_weight_memory
        self._w_energy = settings.ranker_weight_energy
        self._w_quality = settings.ranker_weight_quality

    def rank(self, candidates: list[CandidateRankInput]) -> RankResponse:
        scored: list[tuple[float, RankedCandidate]] = []
        unrankable: list[RankedCandidate] = []

        for c in candidates:
            result = self._evaluate(c)
            if result.status == "verified" and result.score is not None:
                scored.append((result.score.value, result))
            else:
                unrankable.append(result)

        # Sort by score descending; assign integer rank
        scored.sort(key=lambda x: x[0], reverse=True)
        ranked_list: list[RankedCandidate] = []
        for position, (_, rc) in enumerate(scored, start=1):
            ranked_list.append(rc.model_copy(update={"rank": position}))

        ranked_list.extend(unrankable)
        return RankResponse(
            service_version=self._settings.service_version,
            ranked=ranked_list,
        )

    def _evaluate(self, c: CandidateRankInput) -> RankedCandidate:
        # ── Gate 1: Safety veto ──────────────────────────────
        if c.safety_vetoed:
            return RankedCandidate(
                candidate_id=c.candidate_id,
                status="vetoed",
                evidence_tier="none",
                score=None,
                score_breakdown=None,
                rank=None,
            )

        # ── Gate 2: Verification gate ────────────────────────
        if c.verification_passed is not True:
            return RankedCandidate(
                candidate_id=c.candidate_id,
                status="unverified",
                evidence_tier="none",
                score=None,
                score_breakdown=None,
                rank=None,
            )

        # ── Gate 3: Evidence tier + weighted score ───────────
        runtime = c.runtime_speedup or _UNAVAILABLE
        memory = c.memory_reduction or _UNAVAILABLE
        energy = c.energy_saving or _UNAVAILABLE
        quality = c.quality_delta or _UNAVAILABLE

        raw_score = (
            self._w_runtime * runtime.value
            + self._w_memory * memory.value
            + self._w_energy * energy.value
            + self._w_quality * quality.value
        )

        present = [m for m in [c.runtime_speedup, c.memory_reduction, c.energy_saving, c.quality_delta] if m is not None]
        # Score value_kind is the "weakest" kind among contributors
        score_kind = _weakest_kind(present) if present else ValueKind.UNAVAILABLE
        tier = _evidence_tier(present) if present else "demo_only"

        return RankedCandidate(
            candidate_id=c.candidate_id,
            status="verified",
            evidence_tier=tier,
            score=MetricValue(value=round(raw_score, 4), value_kind=score_kind),
            score_breakdown=ScoreBreakdown(
                runtime_speedup=runtime,
                memory_reduction=memory,
                energy_saving=energy,
                quality_delta=quality,
            ),
            rank=None,  # assigned after sorting
        )


_KIND_PRIORITY = {"measured": 0, "estimated": 1, "predicted": 2, "unavailable": 3}


def _weakest_kind(metrics: list[MetricValue]) -> ValueKind:
    raw = max(metrics, key=lambda m: _KIND_PRIORITY[str(m.value_kind)]).value_kind
    return ValueKind(raw)


def _evidence_tier(metrics: list[MetricValue]) -> EvidenceTier:
    kinds = {m.value_kind for m in metrics}
    if "measured" in kinds:
        return "measured"
    if "estimated" in kinds:
        return "estimated"
    return "demo_only"
