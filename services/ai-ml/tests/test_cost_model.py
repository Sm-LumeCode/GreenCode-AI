"""
Unit tests for detector/cost_model.py, detector/calibrate.py, and evaluation/validate_cost_model.py:
- Verification of exact formulas:
  n_eff = h(n+1)/2 + (1-h)n
  T_orig = L(c_l n_eff + w)
  T_cand = c_b n + L(c_h + w)
  S_est = T_orig / T_cand
  L_star = c_b n / (c_l n_eff - c_h), inf if denom <= 0
  gain g = clip(log2(S_est)/log2(16), 0, 1)
- Calibration data loading and execution
- Grid validation runner
"""
from __future__ import annotations

import math
from pathlib import Path
import pytest

from detector.cost_model import (
    CostModel,
    CostModelResult,
    CostParameters,
    calc_gain,
    calc_l_star,
    calc_n_eff,
    calc_speedup,
    calc_t_cand,
    calc_t_orig,
    evaluate_cost_model,
)
from detector.calibrate import (
    get_machine_info,
    measure_bare_loop_overhead,
    measure_linear_scan_cost,
    measure_set_build_cost,
    measure_set_lookup_cost,
    run_calibration,
)
from evaluation.validate_cost_model import (
    benchmark_cell,
    run_grid_validation,
)


# ─────────────────────────────────────────────────────────────
# 1. Exact Formula Tests
# ─────────────────────────────────────────────────────────────

def test_n_eff_exact_formula() -> None:
    n = 100
    # h = 0 -> worst case (all n elements scanned)
    assert calc_n_eff(n=n, h=0.0) == 100.0

    # h = 1 -> hit case: (n + 1) / 2
    assert calc_n_eff(n=n, h=1.0) == 50.5

    # h = 0.5 -> average between worst case and hit case
    expected_half = 0.5 * (101.0 / 2.0) + 0.5 * 100.0
    assert calc_n_eff(n=n, h=0.5) == expected_half


def test_t_orig_exact_formula() -> None:
    n_eff = 50.0
    L = 10.0
    c_l = 1e-8
    w = 2e-8
    # T_orig = L * (c_l * n_eff + w)
    expected = 10.0 * (1e-8 * 50.0 + 2e-8)
    assert pytest.approx(calc_t_orig(n_eff, L, c_l, w)) == expected


def test_t_cand_exact_formula() -> None:
    n = 100.0
    L = 10.0
    c_b = 2e-8
    c_h = 5e-9
    w = 2e-8
    # T_cand = c_b * n + L * (c_h + w)
    expected = 2e-8 * 100.0 + 10.0 * (5e-9 + 2e-8)
    assert pytest.approx(calc_t_cand(n, L, c_b, c_h, w)) == expected


def test_speedup_exact_formula() -> None:
    t_orig = 1.0
    t_cand = 0.25
    assert calc_speedup(t_orig, t_cand) == 4.0
    assert calc_speedup(t_orig, 0.0) == 0.0


def test_l_star_exact_formula() -> None:
    n = 1000.0
    c_b = 2e-8
    c_l = 1e-8
    w = 2e-8

    # Positive denominator case
    n_eff = 1000.0
    c_h = 5e-9
    # denom = 1e-8 * 1000 - 5e-9 = 1e-5 - 0.0005e-5 > 0
    expected_l_star = (c_b * n) / (c_l * n_eff - c_h)
    res = calc_l_star(n=n, n_eff=n_eff, c_b=c_b, c_l=c_l, c_h=c_h)
    assert pytest.approx(res) == expected_l_star

    # Denominator <= 0 case (linear scan is faster or equal to set lookup)
    # e.g., tiny n_eff so c_l * n_eff <= c_h
    n_eff_tiny = 0.1
    c_h_large = 1e-7
    inf_res = calc_l_star(n=n, n_eff=n_eff_tiny, c_b=c_b, c_l=c_l, c_h=c_h_large)
    assert math.isinf(inf_res)


def test_gain_exact_formula_and_clipping() -> None:
    # S_est = 1.0 -> gain = 0.0
    assert calc_gain(1.0) == 0.0

    # S_est = 16.0 -> log2(16)/log2(16) = 1.0
    assert calc_gain(16.0) == 1.0

    # S_est = 4.0 -> log2(4)/4 = 2/4 = 0.5
    assert pytest.approx(calc_gain(4.0)) == 0.5

    # S_est = 2.0 -> log2(2)/4 = 1/4 = 0.25
    assert pytest.approx(calc_gain(2.0)) == 0.25

    # Clipping: S_est < 1.0 (slower than original) -> clipped to 0.0
    assert calc_gain(0.5) == 0.0
    assert calc_gain(0.0) == 0.0

    # Clipping: S_est > 16.0 -> clipped to 1.0
    assert calc_gain(64.0) == 1.0
    assert calc_gain(1000.0) == 1.0


# ─────────────────────────────────────────────────────────────
# 2. Cost Model Evaluation Tests
# ─────────────────────────────────────────────────────────────

def test_cost_model_evaluation_result() -> None:
    params = CostParameters(
        c_l=1.2e-8,
        c_b=1.5e-8,
        c_h=8.0e-9,
        w=2.0e-8,
    )
    model = CostModel(params=params)

    # Large n and L -> should yield strong speedup and is_worthwhile = True
    res = model.evaluate(n=1000, L=100, h=0.0)
    assert isinstance(res, CostModelResult)
    assert res.n == 1000
    assert res.L == 100
    assert res.h == 0.0
    assert res.n_eff == 1000.0
    assert res.speedup > 10.0
    assert res.is_worthwhile is True
    assert res.gain > 0.5

    # Small L=1 with small n=5 -> candidate set overhead exceeds scan cost
    res_small = model.evaluate(n=5, L=1, h=1.0)
    assert res_small.is_worthwhile is False


def test_cost_model_from_file(tmp_path: Path) -> None:
    calib_file = tmp_path / "test_calibration.json"
    calib_data = {
        "parameters": {
            "c_l": 1.0e-8,
            "c_b": 2.0e-8,
            "c_h": 5.0e-9,
            "w": 1.5e-8,
        }
    }
    import json
    with open(calib_file, "w") as f:
        json.dump(calib_data, f)

    model = CostModel.from_file(calib_file)
    assert model.params.c_l == 1.0e-8
    assert model.params.c_b == 2.0e-8


# ─────────────────────────────────────────────────────────────
# 3. Calibration Component Tests
# ─────────────────────────────────────────────────────────────

def test_machine_info() -> None:
    info = get_machine_info()
    assert "platform" in info
    assert "python_version" in info
    assert "cpu_count" in info
    assert info["cpu_count"] >= 1


def test_micro_benchmarks_return_positive_numbers() -> None:
    w = measure_bare_loop_overhead(repeats=9, inner_iters=10_000)
    assert w > 0.0

    c_l = measure_linear_scan_cost(n=100, w=w, repeats=9, inner_iters=100)
    assert c_l > 0.0

    c_b = measure_set_build_cost(n=100, w=w, repeats=9, inner_iters=50)
    assert c_b > 0.0

    c_h = measure_set_lookup_cost(n=100, w=w, repeats=9, inner_iters=1000)
    assert c_h > 0.0


def test_run_calibration_writes_json(tmp_path: Path) -> None:
    out_file = tmp_path / "calibration.json"
    data = run_calibration(n=500, repeats=9, output_path=out_file)
    assert out_file.exists()
    assert "parameters" in data
    assert "timestamp" in data
    assert "machine_info" in data
    assert data["parameters"]["c_l"] > 0.0
    assert data["parameters"]["c_b"] > 0.0
    assert data["parameters"]["c_h"] > 0.0
    assert data["parameters"]["w"] > 0.0


# ─────────────────────────────────────────────────────────────
# 4. Grid Validation Tests
# ─────────────────────────────────────────────────────────────

def test_benchmark_cell() -> None:
    t_orig, t_cand = benchmark_cell(n=50, L=5, h=1.0, repeats=2)
    assert t_orig > 0.0
    assert t_cand > 0.0


def test_run_grid_validation_quick() -> None:
    # Quick grid with 2 points to verify metrics computation
    report = run_grid_validation(
        n_values=[10, 50],
        l_values=[1, 10],
        h_values=[0.0],
        repeats=2,
    )
    assert report.total_points == 4
    assert 0.0 <= report.share_within_1_5x <= 100.0
    assert 0.0 <= report.share_within_2_0x <= 100.0
    assert 0.0 <= report.decision_agreement_rate <= 100.0
    assert report.median_log2_error >= 0.0
    d = report.to_dict()
    assert "median_log2_error" in d
    assert "decision_agreement_rate" in d
