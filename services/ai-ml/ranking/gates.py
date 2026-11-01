"""
ranking/gates.py
================
Eligibility checks for the new ranking pipeline (Phase 2, Part B).

These gates are separate from the existing ranker.py gates and must not
modify that file.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.schemas.models import CandidateRankInput, EvidenceTier


@dataclass(frozen=True)
class EligibilityResult:
    """Result of eligibility evaluation for a single candidate."""

    candidate_id: str
    eligible: bool
    reason: Optional[str]  # None if eligible
    tier: EvidenceTier


def check_eligibility(candidate: CandidateRankInput) -> EligibilityResult:
    """
    Evaluate whether a candidate is eligible for ranking.

    Gate 1 – Safety veto: safety_vetoed=True → ineligible (vetoed).
    Gate 2 – Verification: verification_passed must be True → ineligible (unverified).
    Gate 3 – Evidence tier: classify the candidate's tier.

    Returns
    -------
    EligibilityResult with eligible=True and the assigned tier if the candidate
    passes both gates; otherwise eligible=False with reason.
    """
    # Gate 1: safety veto
    if candidate.safety_vetoed:
        return EligibilityResult(
            candidate_id=candidate.candidate_id,
            eligible=False,
            reason="safety_vetoed",
            tier="none",
        )

    # Gate 2: verification
    if candidate.verification_passed is not True:
        return EligibilityResult(
            candidate_id=candidate.candidate_id,
            eligible=False,
            reason="unverified",
            tier="none",
        )

    # Gate 3: assign evidence tier
    tier = _assign_tier(candidate)
    return EligibilityResult(
        candidate_id=candidate.candidate_id,
        eligible=True,
        reason=None,
        tier=tier,
    )


def _assign_tier(candidate: CandidateRankInput) -> EvidenceTier:
    """
    Assign evidence tier based on runtime_speedup value_kind.

    Tier A (measured):   runtime_speedup.value_kind == "measured"
    Tier B (estimated):  runtime_speedup.value_kind == "estimated"
    Tier C (demo_only):  no measured/estimated runtime speedup present
    """
    metrics = (candidate.runtime_speedup, candidate.memory_reduction, candidate.energy_saving)
    kinds = {str(metric.value_kind) for metric in metrics if metric is not None}
    if "measured" in kinds:
        return "measured"
    if "estimated" in kinds:
        return "estimated"
    return "demo_only"
