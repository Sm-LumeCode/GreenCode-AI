"""
GreenCode AI - Opportunity Evaluation Package.
Re-exports the calibrated cost model for opportunity scoring.
"""
from __future__ import annotations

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

__all__ = [
    "CostModel",
    "CostModelResult",
    "CostParameters",
    "calc_gain",
    "calc_l_star",
    "calc_n_eff",
    "calc_speedup",
    "calc_t_cand",
    "calc_t_orig",
    "evaluate_cost_model",
]

