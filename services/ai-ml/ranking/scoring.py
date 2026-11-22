"""
ranking/scoring.py
==================
New scoring implementation for Phase 2, Part B.

Uses weights loaded from ranking/config/weights.yaml:
  w_speed:  0.60
  w_memory: 0.15
  w_energy: 0.25
  lambda_r: 0.25   # risk penalty coefficient
  lambda_c: 0.10   # complexity penalty coefficient

NOTE: This is a SEPARATE implementation from ranking/ranker.py which uses
different weights (0.4/0.2/0.3/0.1). Do NOT modify ranking/ranker.py.

Score formula:
  x_speed  = clip(speedup - 1.0, using CI lower bound; dead zone [-0.05, 0.05])
  x_mem    = memory_reduction_ratio (0 if unavailable)
  x_energy = energy_saving_ratio    (0 if unavailable; measured/estimated only)

  available_weights = sum of weights for available metrics
  U = (w_speed * x_speed + w_memory * x_mem + w_energy * x_energy) / available_weights

  score = U - lambda_r * risk_score - lambda_c * complexity_score

Tier ordering for ties: Tier A > Tier B > Tier C.
"""
from __future__ import annotations

import pathlib
from dataclasses import dataclass, field
from typing import Optional

from app.schemas.models import CandidateRankInput, EvidenceTier, MetricValue

from ranking.gates import EligibilityResult, check_eligibility
from ranking.tiers import compare_tiers, tier_priority

# ─────────────────────────────────────────────────────────────────────────────
# Default weights (used when YAML is unavailable)
# ─────────────────────────────────────────────────────────────────────────────
_DEFAULTS = {
    "w_speed": 0.55,
    "w_memory": 0.15,
    "w_energy": 0.25,
    "w_quality": 0.05,
    "lambda_r": 0.25,
    "lambda_c": 0.10,
}

_WEIGHTS_PATH = pathlib.Path(__file__).resolve().parent / "config" / "weights.yaml"


def _load_weights() -> dict[str, float]:
    """Load weights from YAML; fall back to defaults on any error."""
    try:
        import yaml
        with open(_WEIGHTS_PATH, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh)
        if isinstance(data, dict):
            return {k: float(data.get(k, _DEFAULTS[k])) for k in _DEFAULTS}
    except Exception:
        pass
    return dict(_DEFAULTS)


# ─────────────────────────────────────────────────────────────────────────────
# Score result dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ScoringResult:
    """Detailed result of scoring a single candidate."""

    candidate_id: str
    eligible: bool
    ineligibility_reason: Optional[str]
    tier: EvidenceTier
    score: Optional[float]        # None if ineligible
    x_speed: float = 0.0
    x_memory: float = 0.0
    x_energy: float = 0.0
    x_quality: float = 0.0
    utility: float = 0.0
    risk_penalty: float = 0.0
    complexity_penalty: float = 0.0
    weights_used: dict[str, float] = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
# Dead-zone helper
# ─────────────────────────────────────────────────────────────────────────────

def _apply_dead_zone(raw: float, lo: float = -0.05, hi: float = 0.05) -> float:
    """Return 0.0 if raw is within [lo, hi] (dead zone), else return raw."""
    # Use a tiny tolerance so decimal boundaries such as 1.05 - 1.0 do not
    # escape the dead zone due to binary floating point representation.
    if lo - 1e-12 <= raw <= hi + 1e-12:
        return 0.0
    return raw


def _compute_x_speed(
    runtime_speedup: Optional[MetricValue],
    ci_lower: Optional[float] = None,
) -> float:
    """
    Compute x_speed from runtime_speedup MetricValue.

    - If ci_lower (bootstrap speedup CI lower bound) is available, use
      max(0, ci_lower - 1.0) as the raw value for the dead-zone check.
    - Otherwise use speedup.value - 1.0.
    - Dead zone: if 0.95 <= speedup <= 1.05 (i.e. raw in [-0.05, 0.05]),
      treat as 0.

    Missing / unavailable: returns 0.0.
    """
    if runtime_speedup is None or str(runtime_speedup.value_kind) not in ("measured", "estimated"):
        return 0.0
    kind = str(runtime_speedup.value_kind)
    if kind == "unavailable":
        return 0.0

    speedup_val = runtime_speedup.value

    if ci_lower is not None:
        raw = max(0.0, ci_lower - 1.0)
    else:
        raw = speedup_val - 1.0

    return min(1.0, max(0.0, _apply_dead_zone(raw)))


def _compute_x_memory(memory_reduction: Optional[MetricValue]) -> float:
    """
    Compute x_memory. 0 if unavailable or None.
    Accepts measured or estimated.
    """
    if memory_reduction is None:
        return 0.0
    kind = str(memory_reduction.value_kind)
    if kind not in ("measured", "estimated"):
        return 0.0
    return min(1.0, max(0.0, float(memory_reduction.value)))


def _compute_x_energy(energy_saving: Optional[MetricValue]) -> float:
    """
    Compute x_energy. 0 if unavailable/None or value_kind is not
    measured or estimated (energy must be directly measured/estimated).
    """
    if energy_saving is None:
        return 0.0
    kind = str(energy_saving.value_kind)
    if kind not in ("measured", "estimated"):
        return 0.0
    return min(1.0, max(0.0, float(energy_saving.value)))


def _compute_x_quality(quality_delta: Optional[MetricValue]) -> float:
    """Use a positive predicted quality delta as a bounded utility component."""
    if quality_delta is None or str(quality_delta.value_kind) != "predicted":
        return 0.0
    return min(1.0, max(0.0, float(quality_delta.value)))


# ─────────────────────────────────────────────────────────────────────────────
# Explicit caller-supplied risk and complexity signals.
# ─────────────────────────────────────────────────────────────────────────────

def _compute_risk_score(candidate: CandidateRankInput) -> float:
    """
    Risk score in [0, 1] based on verification status and available fields.
    Higher = riskier.

    Unknown risk remains neutral; callers may supply an assessed signal.
    """
    return candidate.risk_score if candidate.risk_score is not None else 0.0


def _compute_complexity_score(candidate: CandidateRankInput) -> float:
    """
    Complexity score in [0, 1].
    Unknown complexity remains neutral; callers may supply an assessed signal.
    """
    return candidate.complexity_score if candidate.complexity_score is not None else 0.0


# ─────────────────────────────────────────────────────────────────────────────
# Core scorer
# ─────────────────────────────────────────────────────────────────────────────

class CandidateScorer:
    """
    Score a list of candidates using the Phase 2 scoring formula.

    This is the canonical implementation used by the API compatibility ranker.
    """

    def __init__(self, weights: Optional[dict[str, float]] = None) -> None:
        self._w = weights if weights is not None else _load_weights()

    @property
    def weights(self) -> dict[str, float]:
        return dict(self._w)

    def score_candidate(
        self,
        candidate: CandidateRankInput,
        ci_lower: Optional[float] = None,
    ) -> ScoringResult:
        """
        Score a single candidate.

        Parameters
        ----------
        candidate : CandidateRankInput
        ci_lower  : optional bootstrap CI lower bound for runtime speedup

        Returns
        -------
        ScoringResult; score=None if ineligible.
        """
        eligibility: EligibilityResult = check_eligibility(candidate)
        if not eligibility.eligible:
            return ScoringResult(
                candidate_id=candidate.candidate_id,
                eligible=False,
                ineligibility_reason=eligibility.reason,
                tier=eligibility.tier,
                score=None,
            )

        w = self._w
        x_speed = _compute_x_speed(candidate.runtime_speedup, ci_lower)
        x_mem = _compute_x_memory(candidate.memory_reduction)
        x_energy = _compute_x_energy(candidate.energy_saving)
        x_quality = _compute_x_quality(candidate.quality_delta)

        # Determine which weights are "active" (metric is available / contributes)
        speed_available = (
            candidate.runtime_speedup is not None
            and str(candidate.runtime_speedup.value_kind) in ("measured", "estimated")
        )
        mem_available = (
            candidate.memory_reduction is not None
            and str(candidate.memory_reduction.value_kind) in ("measured", "estimated")
        )
        energy_available = (
            candidate.energy_saving is not None
            and str(candidate.energy_saving.value_kind) in ("measured", "estimated")
        )
        quality_available = (
            candidate.quality_delta is not None
            and str(candidate.quality_delta.value_kind) == "predicted"
        )

        available_weight = (
            (w["w_speed"] if speed_available else 0.0)
            + (w["w_memory"] if mem_available else 0.0)
            + (w["w_energy"] if energy_available else 0.0)
            + (w["w_quality"] if quality_available else 0.0)
        )

        if available_weight > 0:
            utility = (
                w["w_speed"] * x_speed
                + w["w_memory"] * x_mem
                + w["w_energy"] * x_energy
                + w["w_quality"] * x_quality
            ) / available_weight
        else:
            utility = 0.0

        risk_score = _compute_risk_score(candidate)
        complexity_score = _compute_complexity_score(candidate)

        final_score = utility - w["lambda_r"] * risk_score - w["lambda_c"] * complexity_score
        final_score = min(1.0, max(0.0, final_score))
        if available_weight == 0:
            return ScoringResult(
                candidate_id=candidate.candidate_id,
                eligible=False,
                ineligibility_reason="no_usable_evidence",
                tier=eligibility.tier,
                score=None,
                weights_used=dict(w),
            )
        if final_score <= 0.0:
            return ScoringResult(
                candidate_id=candidate.candidate_id,
                eligible=False,
                ineligibility_reason="no_positive_benefit",
                tier=eligibility.tier,
                score=None,
                x_speed=x_speed,
                x_memory=x_mem,
                x_energy=x_energy,
                x_quality=x_quality,
                utility=utility,
                risk_penalty=w["lambda_r"] * risk_score,
                complexity_penalty=w["lambda_c"] * complexity_score,
                weights_used=dict(w),
            )

        return ScoringResult(
            candidate_id=candidate.candidate_id,
            eligible=True,
            ineligibility_reason=None,
            tier=eligibility.tier,
            score=final_score,
            x_speed=x_speed,
            x_memory=x_mem,
            x_energy=x_energy,
            x_quality=x_quality,
            utility=utility,
            risk_penalty=w["lambda_r"] * risk_score,
            complexity_penalty=w["lambda_c"] * complexity_score,
            weights_used=dict(w),
        )

    def rank_candidates(
        self,
        candidates: list[CandidateRankInput],
        ci_lowers: Optional[list[Optional[float]]] = None,
    ) -> list[ScoringResult]:
        """
        Score and rank all candidates deterministically.

        Eligible candidates are sorted by:
          1. score (descending)
          2. tier priority (ascending = better tier wins on tie)
          3. candidate_id (ascending, for full determinism)

        Ineligible candidates are appended at the end.

        Parameters
        ----------
        candidates : list of CandidateRankInput
        ci_lowers  : optional per-candidate CI lower bounds (same order as candidates)
        """
        resolved_ci_lowers: list[Optional[float]] = (
            [None] * len(candidates) if ci_lowers is None else ci_lowers
        )

        scored: list[ScoringResult] = []
        ineligible: list[ScoringResult] = []

        for cand, ci_lo in zip(candidates, resolved_ci_lowers):
            result = self.score_candidate(cand, ci_lower=ci_lo)
            if result.eligible:
                scored.append(result)
            else:
                ineligible.append(result)

        # Stable, deterministic sort
        scored.sort(
            key=lambda r: (
                -(r.score if r.score is not None else float("-inf")),
                tier_priority(r.tier),
                r.candidate_id,
            )
        )
        ineligible.sort(key=lambda result: (result.ineligibility_reason or "", result.candidate_id))

        return scored + ineligible
