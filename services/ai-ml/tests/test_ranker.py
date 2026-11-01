"""Tests for the candidate ranker — three-gate pipeline."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
import pytest
from pydantic import SecretStr

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from app.config import Settings
from app.schemas.models import CandidateRankInput, MetricValue
from ranking.ranker import CandidateRanker


def test_settings_redact_groq_api_key_from_display_and_serialization():
    secret = "gsk_actual_key_1234"
    settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr(secret))

    assert secret not in repr(settings)
    assert secret not in str(settings.model_dump())
    assert secret not in settings.model_dump_json()
    assert "**********" in repr(settings)


def _settings(**overrides: Any) -> Settings:
    defaults: dict[str, Any] = dict(
        GREENCODE_MODE="live",
        RANKER_WEIGHT_RUNTIME=0.4,
        RANKER_WEIGHT_MEMORY=0.2,
        RANKER_WEIGHT_ENERGY=0.3,
        RANKER_WEIGHT_QUALITY=0.1,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _measured(v: float) -> MetricValue:
    return MetricValue(value=v, value_kind="measured")


def _estimated(v: float) -> MetricValue:
    return MetricValue(value=v, value_kind="estimated")


class TestGate1SafetyVeto:
    def test_vetoed_candidate_gets_no_rank(self):
        ranker = CandidateRanker(_settings())
        c = CandidateRankInput(
            candidate_id="c1",
            opportunity_id="o1",
            safety_vetoed=True,
            verification_passed=True,
        )
        resp = ranker.rank([c])
        result = resp.ranked[0]
        assert result.status == "vetoed"
        assert result.rank is None
        assert result.score is None


class TestGate2VerificationGate:
    def test_unverified_candidate_gets_no_rank(self):
        ranker = CandidateRanker(_settings())
        c = CandidateRankInput(
            candidate_id="c2",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=False,
        )
        resp = ranker.rank([c])
        result = resp.ranked[0]
        assert result.status == "unverified"
        assert result.rank is None

    def test_none_verification_treated_as_unverified(self):
        ranker = CandidateRanker(_settings())
        c = CandidateRankInput(
            candidate_id="c3",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=None,  # not yet verified
        )
        resp = ranker.rank([c])
        assert resp.ranked[0].status == "unverified"


class TestGate3Scoring:
    def _rank_kind(self, runtime, quality):
        ranker = CandidateRanker(_settings())
        result = ranker.rank([CandidateRankInput(
            candidate_id="provenance", opportunity_id="o1", verification_passed=True,
            runtime_speedup=runtime, quality_delta=quality,
        )]).ranked[0]
        return result

    def test_measured_runtime_and_measured_quality_provenance(self):
        result = self._rank_kind(_measured(1.5), _measured(0.2))
        assert result.score is not None and result.score.value_kind == "measured"

    def test_measured_runtime_and_predicted_quality_provenance(self):
        result = self._rank_kind(_measured(1.5), MetricValue(value=0.2, value_kind="predicted"))
        assert result.score is not None and result.score.value_kind == "predicted"

    def test_estimated_runtime_and_measured_quality_provenance(self):
        result = self._rank_kind(_estimated(1.5), _measured(0.2))
        assert result.score is not None and result.score.value_kind == "estimated"

    def test_mixed_measured_estimated_and_predicted_provenance(self):
        ranker = CandidateRanker(_settings())
        result = ranker.rank([CandidateRankInput(
            candidate_id="mixed", opportunity_id="o1", verification_passed=True,
            runtime_speedup=_measured(1.5), energy_saving=_estimated(0.3),
            quality_delta=MetricValue(value=0.2, value_kind="predicted"),
        )]).ranked[0]
        assert result.score is not None and result.score.value_kind == "predicted"

    def test_unavailable_quality_does_not_change_runtime_provenance(self):
        result = self._rank_kind(_measured(1.5), MetricValue(value=0.0, value_kind="unavailable"))
        assert result.score is not None and result.score.value_kind == "measured"

    def test_failed_or_ineligible_candidate_has_no_score_provenance(self):
        result = CandidateRanker(_settings()).rank([CandidateRankInput(
            candidate_id="failed", opportunity_id="o1", verification_passed=False,
            runtime_speedup=_measured(2), quality_delta=MetricValue(value=1, value_kind="predicted"),
        )]).ranked[0]
        assert result.score is None and result.status == "unverified"

    def test_verified_candidate_gets_rank(self):
        ranker = CandidateRanker(_settings())
        c = CandidateRankInput(
            candidate_id="c4",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=_measured(1.8),
            memory_reduction=_estimated(0.12),
            energy_saving=_estimated(0.09),
            quality_delta=MetricValue(value=0.03, value_kind="predicted"),
        )
        resp = ranker.rank([c])
        result = resp.ranked[0]
        assert result.status == "verified"
        assert result.rank == 1
        assert result.score is not None
        assert result.score.value > 0

    def test_ranking_order_highest_score_first(self):
        ranker = CandidateRanker(_settings())
        low = CandidateRankInput(
            candidate_id="low",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=_measured(0.1),
        )
        high = CandidateRankInput(
            candidate_id="high",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=_measured(2.5),
            energy_saving=_estimated(0.5),
        )
        resp = ranker.rank([low, high])
        ranked_ids = [r.candidate_id for r in resp.ranked if r.rank]
        assert ranked_ids[0] == "high"

    def test_score_value_kind_is_weakest(self):
        """Score value_kind should be the weakest kind among inputs."""
        ranker = CandidateRanker(_settings())
        c = CandidateRankInput(
            candidate_id="c5",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=_measured(1.0),
            energy_saving=_estimated(0.5),  # estimated is weaker than measured
        )
        resp = ranker.rank([c])
        result = resp.ranked[0]
        assert result.score is not None
        assert result.score.value_kind == "estimated"

    def test_score_uses_authoritative_yaml_weights_and_stays_bounded(self):
        """The canonical YAML scorer is used and score remains in the specified range."""
        custom_settings = _settings(
            RANKER_WEIGHT_RUNTIME=0.7,
            RANKER_WEIGHT_MEMORY=0.1,
            RANKER_WEIGHT_ENERGY=0.1,
            RANKER_WEIGHT_QUALITY=0.1,
        )
        ranker = CandidateRanker(custom_settings)
        c = CandidateRankInput(
            candidate_id="c-weighted",
            opportunity_id="o1",
            safety_vetoed=False,
            verification_passed=True,
            runtime_speedup=_measured(2.0),
            memory_reduction=_measured(1.0),
            energy_saving=_measured(1.0),
            quality_delta=_measured(1.0),
        )
        resp = ranker.rank([c])
        assert resp.ranked[0].score is not None
        assert 0.0 <= resp.ranked[0].score.value <= 1.0
        assert resp.ranked[0].explanation

    def test_unranked_candidates_have_stable_id_order(self):
        ranker = CandidateRanker(_settings())
        candidates = [
            CandidateRankInput(candidate_id="z", opportunity_id="o", verification_passed=False),
            CandidateRankInput(candidate_id="a", opportunity_id="o", verification_passed=False),
        ]
        first = [item.candidate_id for item in ranker.rank(candidates).ranked]
        second = [item.candidate_id for item in ranker.rank(list(reversed(candidates))).ranked]
        assert first == second == ["a", "z"]


class TestRankerWeightValidation:
    def test_weights_not_summing_to_one_raises_error(self):
        with pytest.raises(ValueError, match="must sum to approximately 1.0"):
            Settings(
                RANKER_WEIGHT_RUNTIME=0.5,
                RANKER_WEIGHT_MEMORY=0.5,
                RANKER_WEIGHT_ENERGY=0.5,
                RANKER_WEIGHT_QUALITY=0.5,
            )

    def test_negative_weight_raises_error(self):
        with pytest.raises(ValueError, match="must be non-negative"):
            Settings(
                RANKER_WEIGHT_RUNTIME=-0.1,
                RANKER_WEIGHT_MEMORY=0.5,
                RANKER_WEIGHT_ENERGY=0.3,
                RANKER_WEIGHT_QUALITY=0.3,
            )
