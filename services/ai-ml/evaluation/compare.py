"""
evaluation/compare.py
Comparison utilities: metrics, Wilson CI, McNemar test, bootstrap CI.
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from numpy.typing import NDArray


# ─────────────────────────────────────────────────────────────────────────────
# Wilson 95% confidence interval
# ─────────────────────────────────────────────────────────────────────────────

def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """
    Wilson score interval for a proportion k/n.

    Parameters
    ----------
    k : number of successes
    n : total observations
    z : z-score (default 1.96 for 95% CI)

    Returns
    -------
    (lower, upper) clipped to [0, 1]
    """
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = (z * (p * (1 - p) / n + z**2 / (4 * n**2)) ** 0.5) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


# ─────────────────────────────────────────────────────────────────────────────
# Confusion matrix + per-class metrics
# ─────────────────────────────────────────────────────────────────────────────

def confusion_matrix_counts(
    y_true: Sequence[bool], y_pred: Sequence[bool]
) -> dict[str, int]:
    """Return TP, FP, TN, FN counts."""
    yt = list(y_true)
    yp = list(y_pred)
    tp = sum(1 for a, b in zip(yt, yp) if a and b)
    fp = sum(1 for a, b in zip(yt, yp) if not a and b)
    tn = sum(1 for a, b in zip(yt, yp) if not a and not b)
    fn = sum(1 for a, b in zip(yt, yp) if a and not b)
    return {"TP": tp, "FP": fp, "TN": tn, "FN": fn}


def compute_metrics(
    y_true: Sequence[bool], y_pred: Sequence[bool]
) -> dict[str, float]:
    """
    Compute precision, recall, F1 (positive class), macro_F1, and
    false_safe_rate for a binary classifier.

    false_safe_rate = FN / (FN + TP) = 1 - recall
      Denominator: all ground-truth positive cases.
      Interpretation: rate at which truly-optimizable cases are missed
      (model says 'skip' / 'not worth it' but ground truth is y_opt=True).
    """
    cm = confusion_matrix_counts(y_true, y_pred)
    tp, fp, tn, fn = cm["TP"], cm["FP"], cm["TN"], cm["FN"]

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    # Negative-class metrics for macro F1
    precision_neg = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    recall_neg = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1_neg = (
        2 * precision_neg * recall_neg / (precision_neg + recall_neg)
        if (precision_neg + recall_neg) > 0
        else 0.0
    )
    macro_f1 = (f1 + f1_neg) / 2.0

    # false_safe_rate = FN / (FN + TP)  [= 1 - recall]
    false_safe_rate = fn / (fn + tp) if (fn + tp) > 0 else 0.0

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "macro_f1": macro_f1,
        "false_safe_rate": false_safe_rate,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Wilson CIs for each metric
# ─────────────────────────────────────────────────────────────────────────────

def metrics_with_ci(
    y_true: Sequence[bool], y_pred: Sequence[bool]
) -> dict[str, dict[str, Any]]:
    """
    Return each metric with its Wilson 95% CI.

    For each metric the CI is computed as wilson_ci(k, n) where:
      - precision: k=TP, n=TP+FP
      - recall:    k=TP, n=TP+FN
      - f1:        treated as a proportion; use k=round(f1*n_pos), n=n_pos
      - macro_f1:  k=round(macro_f1*n), n=total
      - false_safe_rate: k=FN, n=FN+TP
    """
    cm = confusion_matrix_counts(y_true, y_pred)
    tp, fp, tn, fn = cm["TP"], cm["FP"], cm["TN"], cm["FN"]
    metrics = compute_metrics(y_true, y_pred)
    n_total = len(list(y_true))

    result: dict[str, dict[str, Any]] = {}

    # precision
    prec_n = tp + fp
    result["precision"] = {
        "value": metrics["precision"],
        "ci": wilson_ci(tp, prec_n),
    }

    # recall
    rec_n = tp + fn
    result["recall"] = {
        "value": metrics["recall"],
        "ci": wilson_ci(tp, rec_n),
    }

    # f1 — approximate via n_positive denominator
    f1_n = tp + fn  # number of positives
    result["f1"] = {
        "value": metrics["f1"],
        "ci": wilson_ci(round(metrics["f1"] * f1_n), f1_n) if f1_n > 0 else (0.0, 0.0),
    }

    # macro_f1 — approximate via total
    result["macro_f1"] = {
        "value": metrics["macro_f1"],
        "ci": wilson_ci(round(metrics["macro_f1"] * n_total), n_total),
    }

    # false_safe_rate = FN/(FN+TP) = 1 - recall; CI mirrors recall
    fsr_n = fn + tp
    result["false_safe_rate"] = {
        "value": metrics["false_safe_rate"],
        "ci": wilson_ci(fn, fsr_n),
    }

    result["confusion_matrix"] = cm
    return result


# ─────────────────────────────────────────────────────────────────────────────
# McNemar test (continuity-corrected)
# ─────────────────────────────────────────────────────────────────────────────

def mcnemar_test(
    y_true: Sequence[bool],
    y_pred_a: Sequence[bool],
    y_pred_b: Sequence[bool],
) -> dict[str, float]:
    """
    Continuity-corrected McNemar test comparing classifier A vs B.

    b = cases where A correct, B wrong
    c = cases where A wrong, B correct
    statistic = (|b - c| - 1)^2 / (b + c)

    Returns p-value from chi-squared distribution (df=1).
    """
    yt = list(y_true)
    ya = list(y_pred_a)
    yb = list(y_pred_b)

    b = sum(1 for t, a, bv in zip(yt, ya, yb) if (a == t) and (bv != t))
    c = sum(1 for t, a, bv in zip(yt, ya, yb) if (a != t) and (bv == t))

    if (b + c) == 0:
        return {"statistic": 0.0, "p_value": 1.0, "b": b, "c": c}

    statistic = (abs(b - c) - 1) ** 2 / (b + c)
    # chi-squared CDF approximation (df=1)
    p_value = _chi2_sf(statistic, df=1)
    return {"statistic": statistic, "p_value": p_value, "b": b, "c": c}


def _chi2_sf(x: float, df: int = 1) -> float:
    """Survival function P(chi2 > x) for df=1 using math.erfc."""
    if x <= 0:
        return 1.0
    # For df=1: P(X > x) = erfc(sqrt(x/2))
    return math.erfc(math.sqrt(x / 2))


# ─────────────────────────────────────────────────────────────────────────────
# Paired bootstrap CI for macro-F1 difference
# ─────────────────────────────────────────────────────────────────────────────

def bootstrap_macro_f1_diff(
    y_true: Sequence[bool],
    y_pred_ml: Sequence[bool],
    y_pred_rule: Sequence[bool],
    n_resamples: int = 2000,
    seed: int = 42,
) -> dict[str, float]:
    """
    Paired bootstrap CI for (macro_F1(ML) - macro_F1(rule)).

    Returns observed difference, bootstrap mean, lower and upper 95% CI.
    """
    yt = np.array(list(y_true), dtype=bool)
    ym = np.array(list(y_pred_ml), dtype=bool)
    yr = np.array(list(y_pred_rule), dtype=bool)
    n = len(yt)

    rng = np.random.default_rng(seed)
    diffs: list[float] = []

    for _ in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        d = _macro_f1_np(yt[idx], ym[idx]) - _macro_f1_np(yt[idx], yr[idx])
        diffs.append(d)

    diffs_arr = np.array(diffs)
    observed = _macro_f1_np(yt, ym) - _macro_f1_np(yt, yr)

    return {
        "observed_diff": float(observed),
        "bootstrap_mean": float(np.mean(diffs_arr)),
        "ci_lower": float(np.percentile(diffs_arr, 2.5)),
        "ci_upper": float(np.percentile(diffs_arr, 97.5)),
    }


def _macro_f1_np(y_true: NDArray[np.bool_], y_pred: NDArray[np.bool_]) -> float:
    tp = int(np.sum(y_true & y_pred))
    fp = int(np.sum(~y_true & y_pred))
    tn = int(np.sum(~y_true & ~y_pred))
    fn = int(np.sum(y_true & ~y_pred))

    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

    prec_n = tn / (tn + fn) if (tn + fn) > 0 else 0.0
    rec_n = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1_n = 2 * prec_n * rec_n / (prec_n + rec_n) if (prec_n + rec_n) > 0 else 0.0

    return (f1 + f1_n) / 2.0
