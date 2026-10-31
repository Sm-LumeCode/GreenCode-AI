"""
GreenCode AI - Analytical Cost Model for List-to-Set Optimization.

Formulas:
- n_eff = h * (n + 1) / 2 + (1 - h) * n
- T_orig = L * (c_l * n_eff + w)
- T_cand = c_b * n + L * (c_h + w)
- S_est = T_orig / T_cand
- L_star = c_b * n / (c_l * n_eff - c_h), infinity if the denominator is <= 0
- gain g = clip(log2(S_est) / log2(16), 0, 1)
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Union

from pydantic import BaseModel, Field


def calc_n_eff(n: float, h: float) -> float:
    """
    Compute the effective scan length given container size n and hit rate h.
    Formula: n_eff = h * (n + 1) / 2 + (1 - h) * n
    """
    return h * (n + 1.0) / 2.0 + (1.0 - h) * n


def calc_t_orig(n_eff: float, L: float, c_l: float, w: float) -> float:
    """
    Compute execution time of original linear list scan.
    Formula: T_orig = L * (c_l * n_eff + w)
    """
    return L * (c_l * n_eff + w)


def calc_t_cand(n: float, L: float, c_b: float, c_h: float, w: float) -> float:
    """
    Compute execution time of candidate set-conversion optimization.
    Formula: T_cand = c_b * n + L * (c_h + w)
    """
    return c_b * n + L * (c_h + w)


def calc_speedup(t_orig: float, t_cand: float) -> float:
    """
    Compute estimated speedup S_est = T_orig / T_cand.
    """
    if t_cand <= 0.0:
        return 0.0
    return t_orig / t_cand


def calc_l_star(n: float, n_eff: float, c_b: float, c_l: float, c_h: float) -> float:
    """
    Compute break-even iteration count L_star.
    Formula: L_star = c_b * n / (c_l * n_eff - c_h), infinity if denominator <= 0
    """
    denominator = c_l * n_eff - c_h
    if denominator <= 0.0:
        return float("inf")
    return (c_b * n) / denominator


def calc_gain(speedup: float) -> float:
    """
    Compute normalized optimization gain g.
    Formula: gain g = clip(log2(S_est) / log2(16), 0, 1)
    """
    if speedup <= 0.0:
        return 0.0
    log2_16 = math.log2(16.0)  # 4.0
    raw_gain = math.log2(speedup) / log2_16
    return max(0.0, min(1.0, raw_gain))


class CostParameters(BaseModel):
    """
    Empirically measured calibration coefficients.
    """
    c_l: float = Field(..., description="Per-element linear scan cost (seconds)")
    c_b: float = Field(..., description="Per-element set construction cost (seconds)")
    c_h: float = Field(..., description="Net set hash lookup cost (seconds)")
    w: float = Field(..., description="Bare loop iteration overhead (seconds)")


class CostModelResult(BaseModel):
    """
    Complete cost model evaluation output for a given (n, L, h) scenario.
    """
    n: int
    L: int
    h: float
    n_eff: float
    t_orig: float
    t_cand: float
    speedup: float
    l_star: float
    gain: float
    is_worthwhile: bool = Field(
        ...,
        description="True if estimated speedup >= 1.1x break-even decision threshold",
    )


class CostModel:
    """
    Analytical cost model evaluator for list-to-set transformation.
    """

    def __init__(self, params: CostParameters) -> None:
        self.params = params

    @classmethod
    def from_file(cls, path: Union[str, Path]) -> CostModel:
        """
        Load calibration coefficients from a JSON file.
        """
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Calibration file not found at: {p}")
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Accept either root keys or nested under 'parameters'
        if "parameters" in data:
            coefs = data["parameters"]
        else:
            coefs = data

        params = CostParameters(
            c_l=float(coefs["c_l"]),
            c_b=float(coefs["c_b"]),
            c_h=float(coefs["c_h"]),
            w=float(coefs["w"]),
        )
        return cls(params=params)

    @classmethod
    def default_calibrated(cls) -> CostModel:
        """
        Attempts to load calibration.json from the detector directory,
        or triggers automated calibration if not present.
        """
        default_path = Path(__file__).parent / "calibration.json"
        if default_path.exists():
            return cls.from_file(default_path)

        from detector.calibrate import run_calibration
        calib_data = run_calibration(output_path=default_path)
        return cls(params=CostParameters(**calib_data["parameters"]))

    def evaluate(self, n: int, L: int, h: float = 0.5) -> CostModelResult:
        """
        Evaluate cost model for given container size n, iterations L, and hit rate h.
        """
        c_l = self.params.c_l
        c_b = self.params.c_b
        c_h = self.params.c_h
        w = self.params.w

        n_eff = calc_n_eff(float(n), float(h))
        t_orig = calc_t_orig(n_eff=n_eff, L=float(L), c_l=c_l, w=w)
        t_cand = calc_t_cand(n=float(n), L=float(L), c_b=c_b, c_h=c_h, w=w)
        speedup = calc_speedup(t_orig=t_orig, t_cand=t_cand)
        l_star = calc_l_star(n=float(n), n_eff=n_eff, c_b=c_b, c_l=c_l, c_h=c_h)
        gain = calc_gain(speedup=speedup)
        is_worthwhile = speedup >= 1.1

        return CostModelResult(
            n=n,
            L=L,
            h=h,
            n_eff=n_eff,
            t_orig=t_orig,
            t_cand=t_cand,
            speedup=speedup,
            l_star=l_star,
            gain=gain,
            is_worthwhile=is_worthwhile,
        )


def evaluate_cost_model(
    n: int,
    L: int,
    h: float = 0.5,
    params: Optional[CostParameters] = None,
) -> CostModelResult:
    """
    Convenience function evaluating the cost model.
    """
    if params is None:
        model = CostModel.default_calibrated()
    else:
        model = CostModel(params=params)
    return model.evaluate(n=n, L=L, h=h)
