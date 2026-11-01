"""
tests/test_ranking_v2.py
========================
Property-based tests for the Phase 2 ranking pipeline (ranking/scoring.py).

These tests cover NEW functionality only. Do NOT modify test_ranker.py.
"""
from __future__ import annotations

import sys
from pathlib import Path
import pytest

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from app.schemas.models import CandidateRankInput, MetricValue
from ranking.scoring import CandidateScorer


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _measured(v: float) -> MetricValue:
    return MetricValue(value=v, value_kind="measured")


def _estimated(v: float) -> MetricValue:
    return MetricValue(value=v, value_kind="estimated")


def _predicted(v: float) -> MetricValue:
    return MetricValue(value=v, value_kind="predicted")


def _unavailable(v: float = 0.0) -> MetricValue:
    return MetricValue(value=v, value_kind="unavailable")


def _make_candidate(
    candidate_id: str = "c1",
    safety_vetoed: bool = False,
    verification_passed: bool | None = True,
    runtime_speedup: MetricValue | None = None,
    memory_reduction: MetricValue | None = None,
    energy_saving: MetricValue | None = None,
    quality_delta: MetricValue | None = None,
) -> CandidateRankInput:
    return CandidateRankInput(
        candidate_id=candidate_id,
        opportunity_id="o1",
        safety_vetoed=safety_vetoed,
        verification_passed=verification_passed,
        runtime_speedup=runtime_speedup,
        memory_reduction=memory_reduction,
        energy_saving=energy_saving,
        quality_delta=quality_delta,
    )


_SCORER = CandidateScorer()


# ─────────────────────────────────────────────────────────────────────────────
# Test 1: unverified candidate never outranks an eligible one
# ─────────────────────────────────────────────────────────────────────────────

class TestVerificationGate:
    def test_unverified_never_outranks_eligible(self):
        """
        A candidate with verification_passed=False must never outrank an eligible
        candidate, regardless of how high its speed metric might be.
        """
        eligible = _make_candidate(
            candidate_id="eligible",
            verification_passed=True,
            runtime_speedup=_measured(1.10),  # measurable utility outside the dead zone
        )
        unverified = _make_candidate(
            candidate_id="unverified",
            verification_passed=False,
            runtime_speedup=_measured(100.0),  # astronomically high — should be ignored
        )
        ranked = _SCORER.rank_candidates([unverified, eligible])

        eligible_result = next(r for r in ranked if r.candidate_id == "eligible")
        unverified_result = next(r for r in ranked if r.candidate_id == "unverified")

        assert eligible_result.eligible is True
        assert unverified_result.eligible is False
        # eligible must appear before unverified in the ranking list
        eligible_pos = ranked.index(eligible_result)
        unverified_pos = ranked.index(unverified_result)
        assert eligible_pos < unverified_pos

    def test_safety_vetoed_never_outranks_eligible(self):
        """
        A safety-vetoed candidate must never outrank an eligible candidate.
        """
        eligible = _make_candidate(
            candidate_id="ok",
            verification_passed=True,
            runtime_speedup=_measured(1.1),
        )
        vetoed = _make_candidate(
            candidate_id="vetoed",
            safety_vetoed=True,
            verification_passed=True,
            runtime_speedup=_measured(99.0),
        )
        ranked = _SCORER.rank_candidates([vetoed, eligible])
        ok_pos = next(i for i, r in enumerate(ranked) if r.candidate_id == "ok")
        vetoed_pos = next(i for i, r in enumerate(ranked) if r.candidate_id == "vetoed")
        assert ok_pos < vetoed_pos


# ─────────────────────────────────────────────────────────────────────────────
# Test 2: missing metrics are never treated as zero improvement
# ─────────────────────────────────────────────────────────────────────────────

class TestMissingMetrics:
    def test_none_and_unavailable_produce_same_score(self):
        """
        A candidate with a missing metric (None) must produce the same score
        as a candidate with that metric explicitly set to unavailable.
        """
        # memory_reduction=None
        c_none = _make_candidate(
            candidate_id="c_none",
            verification_passed=True,
            runtime_speedup=_measured(2.0),
            memory_reduction=None,
        )
        # memory_reduction=unavailable (explicit zero)
        c_unavail = _make_candidate(
            candidate_id="c_unavail",
            verification_passed=True,
            runtime_speedup=_measured(2.0),
            memory_reduction=_unavailable(0.0),
        )
        score_none = _SCORER.score_candidate(c_none)
        score_unavail = _SCORER.score_candidate(c_unavail)

        assert score_none.score is not None
        assert score_unavail.score is not None
        assert abs(score_none.score - score_unavail.score) < 1e-9, (
            f"None metric must equal unavailable metric: {score_none.score} != {score_unavail.score}"
        )

    def test_missing_energy_equals_unavailable_energy(self):
        """energy_saving=None must produce same score as energy_saving=unavailable."""
        c_none = _make_candidate(
            candidate_id="en_none",
            verification_passed=True,
            runtime_speedup=_measured(1.5),
            energy_saving=None,
        )
        c_unavail = _make_candidate(
            candidate_id="en_unavail",
            verification_passed=True,
            runtime_speedup=_measured(1.5),
            energy_saving=_unavailable(0.0),
        )
        s_none = _SCORER.score_candidate(c_none)
        s_unavail = _SCORER.score_candidate(c_unavail)
        assert s_none.score is not None
        assert s_unavail.score is not None
        assert abs(s_none.score - s_unavail.score) < 1e-9

    def test_energy_predicted_treated_as_unavailable(self):
        """energy_saving with value_kind='predicted' must be treated as unavailable (0)."""
        c_predicted = _make_candidate(
            candidate_id="en_pred",
            verification_passed=True,
            runtime_speedup=_measured(1.5),
            energy_saving=_predicted(0.8),  # predicted — should not count
        )
        c_no_energy = _make_candidate(
            candidate_id="no_en",
            verification_passed=True,
            runtime_speedup=_measured(1.5),
            energy_saving=None,
        )
        s_pred = _SCORER.score_candidate(c_predicted)
        s_none = _SCORER.score_candidate(c_no_energy)
        assert s_pred.score is not None
        assert s_none.score is not None
        assert abs(s_pred.score - s_none.score) < 1e-9


# ─────────────────────────────────────────────────────────────────────────────
# Test 3: Ordering is deterministic
# ─────────────────────────────────────────────────────────────────────────────

class TestDeterminism:
    def test_same_inputs_same_order(self):
        """Calling rank_candidates multiple times with the same inputs must give the same order."""
        candidates = [
            _make_candidate("c1", verification_passed=True, runtime_speedup=_measured(2.0)),
            _make_candidate("c2", verification_passed=True, runtime_speedup=_measured(3.0)),
            _make_candidate("c3", verification_passed=True, runtime_speedup=_measured(1.5)),
            _make_candidate("c4", verification_passed=False),
        ]
        result_1 = [r.candidate_id for r in _SCORER.rank_candidates(candidates)]
        result_2 = [r.candidate_id for r in _SCORER.rank_candidates(candidates)]
        result_3 = [r.candidate_id for r in _SCORER.rank_candidates(candidates)]
        assert result_1 == result_2 == result_3

    def test_deterministic_tie_breaking_by_id(self):
        """When scores are equal, ordering must be deterministic (broken by candidate_id)."""
        # Two candidates with identical speedup → same score → tie-break by id
        c_a = _make_candidate("aaa", verification_passed=True, runtime_speedup=_measured(2.0))
        c_b = _make_candidate("bbb", verification_passed=True, runtime_speedup=_measured(2.0))
        result = _SCORER.rank_candidates([c_b, c_a])  # intentionally reversed input
        ids = [r.candidate_id for r in result if r.eligible]
        # Should be sorted by candidate_id ascending on tie
        assert ids == sorted(ids)


# ─────────────────────────────────────────────────────────────────────────────
# Test 4: Tier A > Tier B > Tier C when scores are equal
# ─────────────────────────────────────────────────────────────────────────────

class TestTierOrdering:
    def _same_score_tier_a(self, cid: str) -> CandidateRankInput:
        """Tier A: runtime_speedup with value_kind='measured'."""
        return _make_candidate(
            candidate_id=cid,
            verification_passed=True,
            runtime_speedup=_measured(2.0),
        )

    def _same_score_tier_b(self, cid: str) -> CandidateRankInput:
        """Tier B: runtime_speedup with value_kind='estimated'."""
        return _make_candidate(
            candidate_id=cid,
            verification_passed=True,
            runtime_speedup=_estimated(2.0),
        )

    def _same_score_tier_c(self, cid: str) -> CandidateRankInput:
        """Tier C: no runtime speedup present."""
        return _make_candidate(
            candidate_id=cid,
            verification_passed=True,
            runtime_speedup=None,
        )

    def test_tier_a_before_tier_b_equal_scores(self):
        """Tier A must come before Tier B when both produce the same numeric score."""
        # Use same effective speedup value so scores are equal
        tier_a = self._same_score_tier_a("tier_a")
        tier_b = self._same_score_tier_b("tier_a_b")  # same id prefix → same id tie-break order

        scorer = CandidateScorer()
        sa = scorer.score_candidate(tier_a)
        sb = scorer.score_candidate(tier_b)

        # Scores should be equal (same formula, same value)
        assert sa.score is not None and sb.score is not None
        assert abs(sa.score - sb.score) < 1e-9, f"Scores must be equal: {sa.score} vs {sb.score}"

        ranked = scorer.rank_candidates([tier_b, tier_a])
        ids = [r.candidate_id for r in ranked if r.eligible]
        assert ids[0] == "tier_a", f"Tier A should come first, got: {ids}"

    def test_tier_b_before_tier_c_equal_scores(self):
        """Tier B must come before Tier C when both produce the same numeric score."""
        tier_b = self._same_score_tier_b("tier_b_cand")
        tier_c = self._same_score_tier_c("tier_c_cand")

        scorer = CandidateScorer()
        ranked = scorer.rank_candidates([tier_c, tier_b])
        ids = [r.candidate_id for r in ranked if r.eligible]
        # tier_b must come first
        assert ids[0] == "tier_b_cand", f"Tier B should come first, got: {ids}"

    def test_tier_a_before_tier_c(self):
        """Tier A must come before Tier C."""
        tier_a = self._same_score_tier_a("ta")
        tier_c = self._same_score_tier_c("tc")
        ranked = CandidateScorer().rank_candidates([tier_c, tier_a])
        ids = [r.candidate_id for r in ranked if r.eligible]
        assert ids[0] == "ta"


# ─────────────────────────────────────────────────────────────────────────────
# Test 5: Dead zone — speedup of 1.02 contributes 0 to x_speed
# ─────────────────────────────────────────────────────────────────────────────

class TestDeadZone:
    def test_speedup_1_02_gives_zero_x_speed(self):
        """
        A speedup of 1.02 is within the dead zone [0.95, 1.05]
        (raw = 1.02 - 1.0 = 0.02, which is in [-0.05, 0.05]),
        so x_speed must be 0.
        """
        c = _make_candidate(
            candidate_id="dz",
            verification_passed=True,
            runtime_speedup=_measured(1.02),
        )
        result = _SCORER.score_candidate(c)
        assert result.x_speed == 0.0, f"Expected x_speed=0 for speedup=1.02, got {result.x_speed}"

    def test_speedup_1_05_gives_zero_x_speed(self):
        """Speedup of exactly 1.05 (raw=0.05) is on the dead-zone boundary → 0."""
        c = _make_candidate(
            candidate_id="dz2",
            verification_passed=True,
            runtime_speedup=_measured(1.05),
        )
        result = _SCORER.score_candidate(c)
        assert result.x_speed == 0.0

    def test_speedup_0_95_gives_zero_x_speed(self):
        """Speedup of 0.95 (raw=-0.05) is on the dead-zone boundary → 0 (and clamped to 0)."""
        c = _make_candidate(
            candidate_id="dz3",
            verification_passed=True,
            runtime_speedup=_measured(0.95),
        )
        result = _SCORER.score_candidate(c)
        assert result.x_speed == 0.0

    def test_speedup_1_10_gives_positive_x_speed(self):
        """Speedup of 1.10 (raw=0.10) is outside dead zone → x_speed > 0."""
        c = _make_candidate(
            candidate_id="no_dz",
            verification_passed=True,
            runtime_speedup=_measured(1.10),
        )
        result = _SCORER.score_candidate(c)
        assert result.x_speed > 0.0, f"Expected x_speed > 0 for speedup=1.10, got {result.x_speed}"

    def test_speedup_dead_zone_with_ci_lower(self):
        """
        When ci_lower is provided and ci_lower - 1.0 is within dead zone,
        x_speed must be 0.
        """
        c = _make_candidate(
            candidate_id="ci_dz",
            verification_passed=True,
            runtime_speedup=_measured(1.5),  # nominal speedup high, but CI lower is in dead zone
        )
        result = _SCORER.score_candidate(c, ci_lower=1.03)  # ci_lower - 1.0 = 0.03 → dead zone
        assert result.x_speed == 0.0

    def test_speedup_with_ci_lower_outside_dead_zone(self):
        """
        When ci_lower is provided and ci_lower - 1.0 > 0.05, x_speed > 0.
        """
        c = _make_candidate(
            candidate_id="ci_no_dz",
            verification_passed=True,
            runtime_speedup=_measured(2.0),
        )
        result = _SCORER.score_candidate(c, ci_lower=1.15)  # ci_lower - 1.0 = 0.15 → outside dead zone
        assert result.x_speed > 0.0


class TestScoreBoundariesAndPenalties:
    @pytest.mark.parametrize("speedup", [-100.0, 0.0, 1.0, 1.2, 100.0])
    @pytest.mark.parametrize("ratio", [-10.0, 0.0, 0.5, 1.0, 10.0])
    def test_scores_stay_in_unit_interval(self, speedup: float, ratio: float):
        candidate = _make_candidate(
            candidate_id=f"{speedup}-{ratio}",
            runtime_speedup=_measured(speedup),
            memory_reduction=_estimated(ratio),
            energy_saving=_measured(ratio),
        )
        result = CandidateScorer().score_candidate(candidate)
        if result.score is not None:
            assert 0.0 <= result.score <= 1.0

    def test_risk_and_complexity_penalties_reduce_score(self):
        base = _make_candidate(runtime_speedup=_measured(2.0))
        penalized = _make_candidate(runtime_speedup=_measured(2.0))
        penalized.risk_score = 0.4
        penalized.complexity_score = 0.5
        scorer = CandidateScorer()
        plain_score = scorer.score_candidate(base).score
        penalized_score = scorer.score_candidate(penalized).score
        assert plain_score is not None and penalized_score is not None
        assert penalized_score < plain_score

    def test_no_performance_evidence_is_not_scored(self):
        candidate = _make_candidate(verification_passed=True)
        result = CandidateScorer().score_candidate(candidate)
        assert not result.eligible
        assert result.score is None
        assert result.ineligibility_reason == "no_usable_evidence"

    def test_predicted_quality_contributes_without_becoming_measured_evidence(self):
        candidate = _make_candidate(
            runtime_speedup=_measured(1.5),
            quality_delta=_predicted(0.8),
        )
        result = CandidateScorer().score_candidate(candidate)
        assert result.eligible
        assert result.x_quality == 0.8
        assert result.tier == "measured"
