"""
Evaluation utilities — code quality delta using radon.

Computes McCabe cyclomatic complexity delta between original and
optimized code. Output is tagged value_kind='predicted' (static
analysis estimate, not runtime measurement).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

cc_visit: Any = None
cc_rank: Any = None
try:
    from radon.complexity import cc_visit, cc_rank
    _RADON_AVAILABLE = True
except ImportError:
    _RADON_AVAILABLE = False
    logger.warning("radon not installed; quality_delta will be 0.0 (unavailable).")


@dataclass(frozen=True)
class QualityDelta:
    """Difference in cyclomatic complexity (negative = improvement)."""
    delta: float           # optimized_cc - original_cc; < 0 means improvement
    original_cc: float
    optimized_cc: float
    value_kind: str = "predicted"   # static analysis — never 'measured'


def compute_quality_delta(original_code: str, optimized_code: str) -> QualityDelta:
    """
    Compute the cyclomatic complexity delta between original and optimized code.
    Returns value_kind='predicted' (radon static analysis).
    Returns value_kind='unavailable' if radon is not installed.
    """
    if not _RADON_AVAILABLE:
        return QualityDelta(
            delta=0.0,
            original_cc=0.0,
            optimized_cc=0.0,
            value_kind="unavailable",
        )

    orig_cc = _avg_cc(original_code)
    opt_cc = _avg_cc(optimized_code)
    return QualityDelta(
        delta=round(opt_cc - orig_cc, 4),
        original_cc=orig_cc,
        optimized_cc=opt_cc,
        value_kind="predicted",
    )


def _avg_cc(code: str) -> float:
    if not _RADON_AVAILABLE or cc_visit is None:
        return 1.0
    try:
        blocks = cc_visit(code)
        if not blocks:
            return 1.0
        return float(sum(b.complexity for b in blocks) / len(blocks))
    except SyntaxError:
        return 0.0
