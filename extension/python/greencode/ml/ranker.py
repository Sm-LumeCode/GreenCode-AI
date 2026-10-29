"""
ML Optimization Candidate Ranker
"""

from typing import List
from greencode.core.interfaces import OptimizationRanker
from greencode.core.types import VerifiedCandidate


class MLWeightedOptimizationRanker(OptimizationRanker):
    """Ranks verified optimization candidates based on multi-objective performance improvements."""

    def rank_candidates(
        self, candidates: List[VerifiedCandidate]
    ) -> List[VerifiedCandidate]:
        ranked = []
        for cand in candidates:
            # If tests failed, penalty score
            if not cand.test_result.passed:
                cand.rank_score = -1.0
                continue

            # Multi-objective score: 40% Runtime drop + 35% Energy drop + 25% Confidence
            runtime_score = max(cand.runtime_diff_pct, 0.0)
            energy_score = max(cand.energy_diff_pct, 0.0)
            confidence_score = cand.candidate.confidence * 100.0

            cand.rank_score = (
                0.40 * runtime_score + 0.35 * energy_score + 0.25 * confidence_score
            )
            ranked.append(cand)

        # Sort descending by rank score
        ranked.sort(key=lambda x: x.rank_score, reverse=True)
        return ranked
