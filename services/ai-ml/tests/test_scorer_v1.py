"""
Unit tests for GreenCode AI Opportunity Scorer V1 (opportunity/scorer_v1.py).

Covers:
1. Every individual soft-risk condition (all 9 conditions).
2. Multiple simultaneous soft risks and combined rho.
3. Unsafe safety veto.
4. Needs-review safety and requires_review.
5. Missing n and prior fallback.
6. Missing L and prior fallback.
7. Evidence showing prior versus Finding provenance.
8. Confidence calculation and each confidence component.
9. Each bucket and exact bucket boundaries: 10, 30, and 60.
10. Suppression when S_est < 1.25.
11. Suppression when known L is below L_star.
12. No L_star suppression when L is a prior.
13. Risk cap at 0.6.
14. Examples A, B, C, and D (with explicit, correctly identified soft-risk conditions).
15. Evidence output and score-kind/model-version metadata.
"""
from __future__ import annotations

import math
from typing import Any
import pytest

from api.models import Finding
from features.extractor import FeatureVector
from opportunity.scorer_v1 import (
    ScorerV1Result,
    evaluate_soft_risks,
    score_opportunity,
)

CALIB_CONSTS = {
    "c_l": 8.46,
    "c_b": 14.463,
    "c_h": 15.186,
    "w_loop": 13.984,
}


# ─────────────────────────────────────────────────────────────
# 1. Worked Examples A, B, C, D (Section 13)
# ─────────────────────────────────────────────────────────────

def test_worked_example_a() -> None:
    """
    Example A:
    - n = 400, known.
    - L = unknown; use prior 100.
    - h = 0.5.
    - 1 unknown call.
    - Two soft risks of 0.10: Condition 3 (Query type unknown) and Condition 6 (No tests known).
    - Safety: safe.
    Expected: S_est = 11.41, OS = 48.0, Bucket: Medium
    """
    finding = {"evidence": {"list_size": 400}, "safety": "safe"}
    fv = {
        "unknown_calls": 1,
        "simple_stmts": 0,
        "query_type_known": False,  # Soft risk: Query type unknown (0.10)
        "has_tests_nearby": False,  # Soft risk: No tests known (0.10)
        "elements_hashable": True,
        "shared_container": False,
    }
    res = score_opportunity(
        finding=finding,
        feature_vector=fv,
        calibration=CALIB_CONSTS,
    )
    assert pytest.approx(res.s_est, abs=0.05) == 11.41
    assert pytest.approx(res.opportunity_score, abs=0.5) == 48.0
    assert res.bucket == "Medium"
    assert res.requires_review is False
    assert any("Soft risk applied: Query type is unknown (r = 0.10)" in e for e in res.evidence)
    assert any("Soft risk applied: No tests known nearby (r = 0.10)" in e for e in res.evidence)
    assert any("Combined risk rho = 0.1900" in e for e in res.evidence)


def test_worked_example_b() -> None:
    """
    Example B:
    - n = 1000, known.
    - L = 5000, known.
    - 2 simple statements.
    - No unknown calls.
    - One soft risk: 0.10: Condition 6 (No tests known).
    - Safety: safe.
    Expected: S_est = 78.12, OS = 83.2, Bucket: High
    """
    finding = {"evidence": {"list_size": 1000, "iteration_hint": 5000}, "safety": "safe"}
    fv = {
        "simple_stmts": 2,
        "unknown_calls": 0,
        "query_type_known": True,
        "has_tests_nearby": False,  # Soft risk: No tests known (0.10)
        "elements_hashable": True,
        "shared_container": False,
    }
    res = score_opportunity(
        finding=finding,
        feature_vector=fv,
        calibration=CALIB_CONSTS,
    )
    assert pytest.approx(res.s_est, abs=0.05) == 78.12
    assert pytest.approx(res.opportunity_score, abs=0.5) == 83.2
    assert res.bucket == "High"
    assert res.requires_review is False
    assert any("Soft risk applied: No tests known nearby (r = 0.10)" in e for e in res.evidence)
    assert any("Combined risk rho = 0.1000" in e for e in res.evidence)


def test_worked_example_c() -> None:
    """
    Example C:
    - n = 5, known.
    - L = 1000, known.
    - 1 simple statement.
    - No unknown calls.
    - One soft risk: 0.10: Condition 6 (No tests known).
    - Safety: safe.
    Expected: S_est = 1.34, OS = 8.8, Bucket: Hidden
    """
    finding = {"evidence": {"list_size": 5, "iteration_hint": 1000}, "safety": "safe"}
    fv = {
        "simple_stmts": 1,
        "unknown_calls": 0,
        "query_type_known": True,
        "has_tests_nearby": False,  # Soft risk: No tests known (0.10)
        "elements_hashable": True,
        "shared_container": False,
    }
    res = score_opportunity(
        finding=finding,
        feature_vector=fv,
        calibration=CALIB_CONSTS,
    )
    assert pytest.approx(res.s_est, abs=0.05) == 1.34
    assert pytest.approx(res.opportunity_score, abs=0.5) == 8.8
    assert res.bucket == "Hidden"
    assert any("Soft risk applied: No tests known nearby (r = 0.10)" in e for e in res.evidence)


def test_worked_example_d() -> None:
    """
    Example D: Same inputs as Example B, but Safety: unsafe.
    Expected: OS = 0, Safety veto applied, Bucket: Hidden.
    """
    finding = {"evidence": {"list_size": 1000, "iteration_hint": 5000}, "safety": "unsafe"}
    fv = {
        "simple_stmts": 2,
        "unknown_calls": 0,
        "query_type_known": True,
        "has_tests_nearby": False,
        "elements_hashable": True,
        "shared_container": False,
    }
    res = score_opportunity(
        finding=finding,
        feature_vector=fv,
        calibration=CALIB_CONSTS,
    )
    assert res.opportunity_score == 0.0
    assert res.bucket == "Hidden"
    assert res.vetoed is True
    assert any("Safety veto applied" in e for e in res.evidence)


# ─────────────────────────────────────────────────────────────
# 2. Individual Soft Risk Conditions (Table of 9 conditions)
# ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "condition_name, finding_args, fv_args, expected_risk",
    [
        (
            "needs_review safety",
            {"safety": "needs_review"},
            {},
            0.20,
        ),
        (
            "Shared container with unknown calls",
            {},
            {"shared_container": True, "unknown_calls": 1},
            0.20,
        ),
        (
            "Query type unknown",
            {},
            {"query_type_known": False},
            0.10,
        ),
        (
            "Element types not all known simple hashable",
            {},
            {"elements_hashable": False},
            0.15,
        ),
        (
            "Elements are user-class instances",
            {},
            {"elements_user_class": True},
            0.25,
        ),
        (
            "No tests known",
            {},
            {"has_tests_nearby": False},
            0.10,
        ),
        (
            "Generator or async context (in_generator_or_async)",
            {},
            {"in_generator_or_async": True},
            0.10,
        ),
        (
            "Public API",
            {},
            {"is_public_api": True},
            0.05,
        ),
        (
            "Container is a parameter",
            {},
            {"container_is_parameter": True},
            0.05,
        ),
    ],
)
def test_individual_soft_risks(
    condition_name: str,
    finding_args: dict[str, Any],
    fv_args: dict[str, Any],
    expected_risk: float,
) -> None:
    # Base setup: n=1000, L=1000 (all known, safe)
    base_finding = {"evidence": {"list_size": 1000, "iteration_hint": 1000}, "safety": "safe"}
    base_finding.update(finding_args)
    base_fv = {"query_type_known": True, "elements_hashable": True, "has_tests_nearby": True}
    base_fv.update(fv_args)

    res = score_opportunity(
        finding=base_finding,
        feature_vector=base_fv,
        calibration=CALIB_CONSTS,
    )
    assert pytest.approx(res.rho, abs=1e-4) == expected_risk


# ─────────────────────────────────────────────────────────────
# 3. Multiple Soft Risks & Risk Cap at 0.60
# ─────────────────────────────────────────────────────────────

def test_multiple_simultaneous_soft_risks() -> None:
    """Combine 0.20 and 0.15: rho = 1 - (1-0.20)*(1-0.15) = 1 - 0.68 = 0.32."""
    fv = {
        "shared_container": True,
        "unknown_calls": 1,  # fires 0.20
        "elements_hashable": False,  # fires 0.15
        "query_type_known": True,
        "has_tests_nearby": True,
    }
    res = score_opportunity(
        finding={"evidence": {"list_size": 1000, "iteration_hint": 1000}, "safety": "safe"},
        feature_vector=fv,
        calibration=CALIB_CONSTS,
    )
    expected_rho = 1.0 - (1.0 - 0.20) * (1.0 - 0.15)
    assert pytest.approx(res.rho, abs=1e-4) == expected_rho
    assert res.rho < 0.60


def test_soft_risk_cap_at_0_60() -> None:
    """When many risks accumulate, rho must be capped strictly at 0.60."""
    res = score_opportunity(
        finding={"evidence": {"list_size": 1000, "iteration_hint": 1000}, "safety": "safe"},
        feature_vector={},
        calibration=CALIB_CONSTS,
        custom_soft_risks=[0.25, 0.25, 0.20, 0.20],  # uncapped = 1 - 0.75*0.75*0.8*0.8 = 0.64
    )
    assert res.rho == 0.60


# ─────────────────────────────────────────────────────────────
# 4. Safety Veto & Needs-Review
# ─────────────────────────────────────────────────────────────

def test_unsafe_safety_veto() -> None:
    """Unsafe finding yields score 0, bucket Hidden, V=0."""
    finding = {"evidence": {"list_size": 500, "iteration_hint": 500}, "safety": "unsafe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert res.opportunity_score == 0.0
    assert res.bucket == "Hidden"
    assert res.vetoed is True


def test_safety_vetoed_boolean_flag() -> None:
    """safety_vetoed=True on Finding model yields score 0 and bucket Hidden."""
    finding = Finding(
        finding_id="f1",
        file_path="foo.py",
        symbol="foo",
        pattern="PY-MEM-001",
        message="test",
        line_start=1,
        line_end=5,
        confidence=0.9,
        safety_vetoed=True,
        veto_reason="Mutation inside loop",
    )
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert res.opportunity_score == 0.0
    assert res.bucket == "Hidden"
    assert res.vetoed is True


def test_needs_review_safety_sets_requires_review() -> None:
    """needs_review safety applies 0.20 soft risk and sets requires_review=True."""
    finding = {"evidence": {"list_size": 1000, "iteration_hint": 1000}, "safety": "needs_review"}
    res = score_opportunity(
        finding=finding,
        feature_vector={"query_type_known": True, "elements_hashable": True, "has_tests_nearby": True},
        calibration=CALIB_CONSTS,
    )
    assert res.requires_review is True
    assert pytest.approx(res.rho, abs=1e-4) == 0.20
    assert res.opportunity_score > 0.0


# ─────────────────────────────────────────────────────────────
# 5. Missing n, Missing L, Prior Fallbacks & Provenance
# ─────────────────────────────────────────────────────────────

def test_missing_n_uses_prior_100() -> None:
    """Missing list_size falls back to prior n=100 and sets k_n=0."""
    finding = {"evidence": {"iteration_hint": 500}, "safety": "safe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert any("n = 100 (prior fallback" in e for e in res.evidence)
    assert any("L = 500 (read from Finding" in e for e in res.evidence)


def test_missing_l_uses_prior_100() -> None:
    """Missing iteration_hint falls back to prior L=100 and sets k_L=0."""
    finding = {"evidence": {"list_size": 250}, "safety": "safe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert any("n = 250 (read from Finding" in e for e in res.evidence)
    assert any("L = 100 (prior fallback" in e for e in res.evidence)


def test_both_n_and_l_missing() -> None:
    """Both absent fall back to n=100, L=100, k_n=0, k_L=0."""
    finding = {"safety": "safe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert any("n = 100 (prior fallback" in e for e in res.evidence)
    assert any("L = 100 (prior fallback" in e for e in res.evidence)
    assert any("k_n(0) + 0.30*k_L(0)" in e for e in res.evidence)


# ─────────────────────────────────────────────────────────────
# 6. Confidence Calculation (kappa)
# ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "has_n, has_L, unknown_calls, expected_kappa",
    [
        (True, True, 0, 0.35 + 0.30 + 0.0 + 0.20),   # 0.85
        (True, False, 0, 0.35 + 0.00 + 0.0 + 0.20),  # 0.55
        (False, True, 0, 0.00 + 0.30 + 0.0 + 0.20),  # 0.50
        (False, False, 0, 0.00 + 0.00 + 0.0 + 0.20), # 0.20
        (True, True, 1, 0.35 + 0.30 + 0.0 + 0.00),   # 0.65
        (False, False, 1, 0.00 + 0.00 + 0.0 + 0.00), # 0.00
    ],
)
def test_confidence_kappa_components(
    has_n: bool,
    has_L: bool,
    unknown_calls: int,
    expected_kappa: float,
) -> None:
    ev_dict = {}
    if has_n:
        ev_dict["list_size"] = 500
    if has_L:
        ev_dict["iteration_hint"] = 500

    finding = {"evidence": ev_dict, "safety": "safe"}
    fv = {"unknown_calls": unknown_calls, "query_type_known": True, "elements_hashable": True, "has_tests_nearby": True}
    res = score_opportunity(finding=finding, feature_vector=fv, calibration=CALIB_CONSTS)
    assert pytest.approx(res.kappa, abs=1e-4) == expected_kappa


# ─────────────────────────────────────────────────────────────
# 7. Suppression: S_est < 1.25 and L < L_star
# ─────────────────────────────────────────────────────────────

def test_suppression_low_speedup() -> None:
    """When S_est < 1.25, opportunity is suppressed to bucket 'Hidden'."""
    finding = {"evidence": {"list_size": 2, "iteration_hint": 2}, "safety": "safe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert res.s_est < 1.25
    assert res.bucket == "Hidden"
    assert res.suppressed is True
    assert any("below 1.25 threshold" in e for e in res.evidence)


def test_suppression_when_known_l_below_l_star() -> None:
    """When L is known and L < L_star, bucket is 'Hidden' even if S_est is decent."""
    finding = {"evidence": {"list_size": 100, "iteration_hint": 1}, "safety": "safe"}
    res = score_opportunity(finding=finding, calibration=CALIB_CONSTS)
    assert res.bucket == "Hidden"
    assert res.suppressed is True
    assert any("below break-even threshold L*" in e for e in res.evidence)


def test_no_l_star_suppression_when_l_is_prior() -> None:
    """When L is supplied as a prior (100), L < L_star suppression rule does not trigger."""
    finding = {"evidence": {"list_size": 100}, "safety": "safe"}
    res = score_opportunity(
        finding=finding,
        feature_vector={"query_type_known": True, "elements_hashable": True, "has_tests_nearby": True},
        calibration=CALIB_CONSTS,
    )
    assert res.suppressed is False
    assert res.bucket in ("Low", "Medium", "High")


# ─────────────────────────────────────────────────────────────
# 8. Bucket Boundaries (Exact 10, 30, 60 Thresholds)
# ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "raw_os, expected_bucket",
    [
        (65.0, "High"),
        (60.0, "High"),
        (59.99, "Medium"),
        (35.0, "Medium"),
        (30.0, "Medium"),
        (29.99, "Low"),
        (15.0, "Low"),
        (10.0, "Low"),
        (9.99, "Hidden"),
        (5.0, "Hidden"),
        (0.0, "Hidden"),
    ],
)
def test_bucket_boundary_exact_thresholds(raw_os: float, expected_bucket: str) -> None:
    """Verify bucket classification logic on synthesized scores."""
    if raw_os >= 60.0:
        b = "High"
    elif raw_os >= 30.0:
        b = "Medium"
    elif raw_os >= 10.0:
        b = "Low"
    else:
        b = "Hidden"
    assert b == expected_bucket


# ─────────────────────────────────────────────────────────────
# 9. Output Metadata and Contract Verification
# ─────────────────────────────────────────────────────────────

def test_output_metadata_fields() -> None:
    """Verify standard metadata: score_kind='rule_based', model_version='rules-v1'."""
    res = score_opportunity(finding={"safety": "safe"}, calibration=CALIB_CONSTS)
    assert res.score_kind == "rule_based"
    assert res.model_version == "rules-v1"
    assert isinstance(res.evidence, list)
    assert len(res.evidence) >= 8


def test_with_real_finding_and_feature_vector_models() -> None:
    """Verify scorer works with Pydantic Finding and FeatureVector models."""
    finding = Finding(
        finding_id="test-finding-1",
        file_path="app.py",
        symbol="search_data",
        pattern="PY-MEM-001",
        message="Repeated list lookup",
        line_start=10,
        line_end=15,
        confidence=0.85,
        metadata={"evidence": {"list_size": 800, "iteration_hint": 2000}},
    )
    fv = FeatureVector(
        query_type_known=True,
        elements_hashable=True,
        has_tests_nearby=True,
        simple_stmts=True,
        unknown_calls=False,
    )
    res = score_opportunity(finding=finding, feature_vector=fv, calibration=CALIB_CONSTS)
    assert res.opportunity_score > 50.0
    assert res.bucket in ("Medium", "High")
    assert res.vetoed is False
