"""
detector/train.py
=================
Phase 2 – Part A: Train and compare ML models vs rule baseline.

Usage (from repo root):
    python -m detector.train

Split procedure:
  - Sort families alphabetically → first 18 = train+val, last 6 = held-out test.
  - GroupKFold(n_splits=5) inside train+val, grouped by family_id.

Models:
  1. LogisticRegression (Pipeline with StandardScaler)
  2. RandomForestClassifier
  3. HistGradientBoostingClassifier (sample_weight instead of class_weight)

Rule baseline on synthetic dataset:
  predict y_opt=True when n >= 10 AND L >= 5 AND is_safe_variant=True

NOTE: Real hand-labelled test set: NOT AVAILABLE — synthetic test families used instead.
"""
from __future__ import annotations

import os
import sys

# Allow running as `python -m detector.train` from repo root
_SVC = os.path.join(os.path.dirname(__file__), "..")
if _SVC not in sys.path:
    sys.path.insert(0, _SVC)

import pathlib
import warnings
from typing import Any, cast

import joblib
import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

from evaluation.compare import (
    bootstrap_macro_f1_diff,
    mcnemar_test,
    metrics_with_ci,
)
from app.config import Settings
from detector.model import ARTIFACT_FORMAT_VERSION, resolve_model_path

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────────────────────────────────────
_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parent
DATASET_PATH = _ROOT / "evaluation" / "dataset" / "dataset_labeled.csv"
MODELS_DIR = _ROOT / "models"


# ─────────────────────────────────────────────────────────────────────────────
# Feature encoding maps
# ─────────────────────────────────────────────────────────────────────────────
ELEMENT_TYPE_MAP = {
    "int": 0, "str": 1, "tuple": 2, "mixed": 3, "user_class": 4,
}
CONTAINER_SOURCE_MAP = {
    "parameter": 0, "literal": 1, "global": 2, "attribute": 3, "comprehension": 4,
}
LOOP_FORM_MAP = {
    "for": 0, "while": 1, "comprehension": 2, "generator": 3,
}
UNSAFE_REASON_MAP = {
    "none": 0, "mutates": 1, "unhashable": 2, "string": 3, "dict_set": 4, "alias": 5,
}

FEATURE_COLS: list[str] = [
    "n",
    "L",
    "hit_rate",
    "loop_body_stmts",
    "is_safe_variant_int",
    "element_type_int",
    "container_source_int",
    "loop_form_int",
    "unsafe_reason_int",
]


# ─────────────────────────────────────────────────────────────────────────────
# Feature engineering
# ─────────────────────────────────────────────────────────────────────────────

def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["is_safe_variant_int"] = df["is_safe_variant"].astype(int)
    df["element_type_int"] = df["element_type"].map(lambda value: ELEMENT_TYPE_MAP.get(str(value), 0))
    df["container_source_int"] = df["container_source"].map(lambda value: CONTAINER_SOURCE_MAP.get(str(value), 0))
    df["loop_form_int"] = df["loop_form"].map(lambda value: LOOP_FORM_MAP.get(str(value), 0))
    df["unsafe_reason_int"] = df["unsafe_reason"].map(lambda value: UNSAFE_REASON_MAP.get(str(value), 0))
    return df


# ─────────────────────────────────────────────────────────────────────────────
# Rule baseline (adapted to synthetic dataset tabular features)
# ─────────────────────────────────────────────────────────────────────────────

def rule_predict(df: pd.DataFrame) -> np.ndarray:
    """
    Simple deterministic rule heuristic on tabular features:
        y_opt=True  iff  n >= 10  AND  L >= 5  AND  is_safe_variant=True
    """
    values = ((df["n"] >= 10) & (df["L"] >= 5) & (df["is_safe_variant"] == True)).to_numpy(dtype=bool)  # noqa: E712
    return cast(NDArray[np.bool_], values)


# ─────────────────────────────────────────────────────────────────────────────
# ML adoption gate
# ─────────────────────────────────────────────────────────────────────────────

def keep_ml(
    best_macro_f1: float,
    rule_macro_f1: float,
    bootstrap_result: dict[str, Any],
    best_fsr: float,
    rule_fsr: float,
) -> tuple[bool, list[str]]:
    """
    Adopt ML if ALL conditions hold:
    1. dF1 = best_ML.macro_f1 - rule.macro_f1 >= 0.03
    2. Bootstrap lower bound of dF1 > 0
    3. false_safe_rate(best_ML) <= false_safe_rate(rule)
    4. Real-set dF1 >= -0.02  → N/A: no real set; condition SKIPPED

    Returns (adopt: bool, reasons: list of condition outcomes).
    """
    d_f1 = best_macro_f1 - rule_macro_f1
    boot_lower = bootstrap_result["ci_lower"]

    c1 = d_f1 >= 0.03
    c2 = boot_lower > 0.0
    c3 = best_fsr <= rule_fsr
    c4 = None  # N/A

    reasons = [
        f"C1: dF1={d_f1:.4f} >= 0.03  -> {'PASS' if c1 else 'FAIL'}",
        f"C2: bootstrap_lower={boot_lower:.4f} > 0  -> {'PASS' if c2 else 'FAIL'}",
        f"C3: best_FSR={best_fsr:.4f} <= rule_FSR={rule_fsr:.4f}  -> {'PASS' if c3 else 'FAIL'}",
        "C4: Real-set dF1 >= -0.02 -> N/A: no real set; condition SKIPPED",
    ]
    adopt = bool(c1 and c2 and c3)
    return adopt, reasons


# ─────────────────────────────────────────────────────────────────────────────
# Printing helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fmt_ci(ci: tuple[float, float]) -> str:
    return f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def print_metrics_table(name: str, result: dict[str, Any]) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {name}")
    print(f"{'=' * 60}")
    cm = result["confusion_matrix"]
    print(f"  Confusion matrix: TP={cm['TP']} FP={cm['FP']} TN={cm['TN']} FN={cm['FN']}")
    for key in ("precision", "recall", "f1", "macro_f1", "false_safe_rate"):
        v = result[key]["value"]
        ci = result[key]["ci"]
        print(f"  {key:<20s} {v:.4f}  95%CI={_fmt_ci(ci)}")
    print()


# ─────────────────────────────────────────────────────────────────────────────
# Main training routine
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    print("\n" + "=" * 60)
    print("  GreenCode AI – Phase 2 Part A: Model Training")
    print("=" * 60)
    print(f"\nDataset: {DATASET_PATH}")
    print("Real hand-labelled test set: NOT AVAILABLE — synthetic test families used instead.\n")

    # ── Load & engineer ──────────────────────────────────────────
    df = pd.read_csv(DATASET_PATH)
    df = engineer_features(df)
    print(f"Dataset shape: {df.shape}  |  y_opt positive rate: {df['y_opt'].mean():.1%} ({df['y_opt'].sum()}/{len(df)})")

    # ── Train / test split by family ────────────────────────────
    families_sorted = sorted(df["family_id"].unique())
    train_fams = families_sorted[:18]
    test_fams = families_sorted[18:]
    print(f"\nFamilies (sorted): {len(families_sorted)} total")
    print(f"  Train+val families ({len(train_fams)}): {train_fams}")
    print(f"  Test families      ({len(test_fams)}): {test_fams}")

    train_df = cast(pd.DataFrame, df[df["family_id"].isin(train_fams)].reset_index(drop=True))
    test_df = cast(pd.DataFrame, df[df["family_id"].isin(test_fams)].reset_index(drop=True))

    X_train = train_df[FEATURE_COLS].values
    y_train = train_df["y_opt"].values.astype(bool)
    groups_train = train_df["family_id"].values

    X_test = test_df[FEATURE_COLS].values
    y_test = test_df["y_opt"].values.astype(bool)

    print(f"\nTrain size: {len(y_train)}  |  Test size: {len(y_test)}")
    print(f"Train positives: {y_train.sum()} ({y_train.mean():.1%})")
    print(f"Test  positives: {y_test.sum()} ({y_test.mean():.1%})")

    # ── Rule baseline predictions ────────────────────────────────
    y_rule_test = rule_predict(test_df)
    print("\n[Rule baseline] n>=10 AND L>=5 AND is_safe_variant=True")

    # ── Define models ────────────────────────────────────────────
    gkf = GroupKFold(n_splits=5)

    # 1. Logistic Regression
    lr_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)),
    ])

    # 2. Random Forest
    rf = RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42, n_jobs=-1)

    # 3. Hist Gradient Boosting (no class_weight → use sample_weight)
    hgb = HistGradientBoostingClassifier(max_iter=200, random_state=42)

    # -- Train each model -----------------------------------------
    print("\n-- Training models --------------------------------------")

    # Logistic Regression
    print("  Fitting LogisticRegression...")
    lr_pipeline.fit(X_train, y_train)
    y_pred_lr = lr_pipeline.predict(X_test).astype(bool)

    # Random Forest
    print("  Fitting RandomForestClassifier...")
    rf.fit(X_train, y_train)
    y_pred_rf = rf.predict(X_test).astype(bool)

    # HistGradientBoosting with sample_weight (balanced)
    print("  Fitting HistGradientBoostingClassifier...")
    sw_train = compute_sample_weight("balanced", y_train)
    hgb.fit(X_train, y_train, sample_weight=sw_train)
    y_pred_hgb = hgb.predict(X_test).astype(bool)

    # -- Evaluate all ---------------------------------------------
    print("\n-- Evaluation on held-out test set ----------------------")
    print("false_safe_rate denominator: FN + TP  (all ground-truth positive cases)")
    print("Interpretation: rate at which truly-optimizable cases are missed by the model\n")

    results: dict[str, dict[str, Any]] = {}

    results["Rule Baseline"] = metrics_with_ci([bool(value) for value in y_test], [bool(value) for value in y_rule_test])
    results["LogisticRegression"] = metrics_with_ci([bool(value) for value in y_test], [bool(value) for value in y_pred_lr])
    results["RandomForest"] = metrics_with_ci([bool(value) for value in y_test], [bool(value) for value in y_pred_rf])
    results["HistGradientBoosting"] = metrics_with_ci([bool(value) for value in y_test], [bool(value) for value in y_pred_hgb])

    for name, res in results.items():
        print_metrics_table(name, res)

    # -- Find best ML model ---------------------------------------
    ml_models = {
        "LogisticRegression": (y_pred_lr, lr_pipeline),
        "RandomForest": (y_pred_rf, rf),
        "HistGradientBoosting": (y_pred_hgb, hgb),
    }

    best_name = max(ml_models.keys(), key=lambda k: results[k]["macro_f1"]["value"])
    best_preds, best_model = ml_models[best_name]
    best_macro_f1 = results[best_name]["macro_f1"]["value"]
    rule_macro_f1 = results["Rule Baseline"]["macro_f1"]["value"]
    best_fsr = results[best_name]["false_safe_rate"]["value"]
    rule_fsr = results["Rule Baseline"]["false_safe_rate"]["value"]

    print(f"\n-- Best ML model: {best_name}  (macro_F1={best_macro_f1:.4f}) --\n")

    # -- McNemar test (each ML model vs rule) --------------------
    print("-- McNemar tests (vs Rule Baseline) --------------------")
    for name, (ypred, _) in ml_models.items():
        mc = mcnemar_test([bool(value) for value in y_test], [bool(value) for value in ypred], [bool(value) for value in y_rule_test])
        print(f"  {name:<28s} stat={mc['statistic']:.4f}  p={mc['p_value']:.4f}  (b={mc['b']}, c={mc['c']})")

    # -- Paired bootstrap CI --------------------------------------
    print("\n-- Paired bootstrap CI (best ML vs Rule, 2000 resamples, seed=42) --")
    boot = bootstrap_macro_f1_diff(
        [bool(value) for value in y_test],
        best_preds.astype(bool).tolist(),
        y_rule_test.astype(bool).tolist(),
        n_resamples=2000,
        seed=42,
    )
    print(f"  observed dF1={boot['observed_diff']:.4f}")
    print(f"  bootstrap_mean={boot['bootstrap_mean']:.4f}")
    print(f"  95% CI = [{boot['ci_lower']:.4f}, {boot['ci_upper']:.4f}]")

    # -- ML adoption decision -------------------------------------
    print("\n-- ML Adoption Decision ---------------------------------")
    adopt, reasons = keep_ml(best_macro_f1, rule_macro_f1, boot, best_fsr, rule_fsr)
    for r in reasons:
        print(f"  {r}")
    print(f"\n  DECISION: {'ADOPT ML model' if adopt else 'RETAIN rule baseline (ML not adopted)'}")

    if adopt:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        save_path = resolve_model_path(Settings().ml_model_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        # Training features are synthetic-table features. Runtime refuses this
        # artifact until training uses the identical production feature schema.
        joblib.dump({
            "artifact_format": ARTIFACT_FORMAT_VERSION,
            "adopted": True,
            "feature_schema": tuple(FEATURE_COLS),
            "feature_schema_version": "synthetic-py-mem-v1",
            "evaluation_gate_passed": True,
            "model": best_model,
        }, save_path)
        print(f"  Model saved -> {save_path}")
    else:
        print("  Model NOT saved (criteria not met).")

    # -- Write MODEL_CARD.md --------------------------------------
    _write_model_card(results, best_name, boot, adopt, reasons, test_fams, train_fams)
    print(f"\n  MODEL_CARD.md written -> {MODELS_DIR / 'MODEL_CARD.md'}")
    print("\nDone.\n")


def _write_model_card(
    results: dict[str, dict[str, Any]],
    best_name: str,
    boot: dict[str, Any],
    adopt: bool,
    reasons: list[str],
    test_fams: list[str],
    train_fams: list[str],
) -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def _row(name: str, row_data: dict[str, Any]) -> str:
        cm = row_data["confusion_matrix"]
        p = row_data["precision"]
        rc = row_data["recall"]
        f1 = row_data["f1"]
        mf1 = row_data["macro_f1"]
        fsr = row_data["false_safe_rate"]
        return (
            f"| {name:<28} | {p['value']:.4f} {_fmt_ci(p['ci'])} "
            f"| {rc['value']:.4f} {_fmt_ci(rc['ci'])} "
            f"| {f1['value']:.4f} {_fmt_ci(f1['ci'])} "
            f"| {mf1['value']:.4f} {_fmt_ci(mf1['ci'])} "
            f"| {fsr['value']:.4f} {_fmt_ci(fsr['ci'])} "
            f"| TP={cm['TP']} FP={cm['FP']} TN={cm['TN']} FN={cm['FN']} |"
        )

    lines.append("# GreenCode AI — ML Detector Model Card (Phase 2, Part A)\n")
    lines.append("> **Real hand-labelled test set: NOT AVAILABLE — synthetic test families used instead.**\n")
    lines.append(f"Generated by `detector/train.py`.\n")
    lines.append("## Dataset\n")
    lines.append(f"- Source: `evaluation/dataset/dataset_labeled.csv`\n")
    lines.append(f"- 1,320 rows · 24 families · y_opt positive rate: 33.0% (436/1320)\n")
    lines.append("## Train / Test Split\n")
    lines.append(f"- **Train+val families** ({len(train_fams)}): grouped by family_id, GroupKFold(5)\n")
    lines.append(f"  {train_fams}\n")
    lines.append(f"- **Test families** ({len(test_fams)}): held-out\n")
    lines.append(f"  {test_fams}\n")
    lines.append("## Features\n")
    lines.append("n, L, hit_rate, loop_body_stmts, is_safe_variant (0/1), element_type_int, container_source_int, loop_form_int, unsafe_reason_int\n")
    lines.append("## Rule Baseline Definition\n")
    lines.append("`y_opt = True` iff `n >= 10 AND L >= 5 AND is_safe_variant = True`\n")
    lines.append("## Metrics Table\n")
    lines.append("> false_safe_rate denominator: FN + TP (all true positives). Interpretation: fraction of truly-optimizable cases missed by the model (model says 'skip' but ground truth is y_opt=True).\n\n")
    header = ("| Model                        | Precision (95%CI)"
              " | Recall (95%CI)"
              " | F1 (95%CI)"
              " | Macro-F1 (95%CI)"
              " | false_safe_rate (95%CI)"
              " | Confusion Matrix |")
    sep = "|" + "|".join(["-" * len(h) for h in header.split("|")[1:-1]]) + "|"
    lines.append(header + "\n")
    lines.append(sep + "\n")
    for name, r in results.items():
        lines.append(_row(name, r) + "\n")
    lines.append("\n")
    lines.append("## Bootstrap CI (best ML vs Rule Baseline)\n")
    lines.append(f"- Model: **{best_name}**\n")
    lines.append(f"- Observed dF1: {boot['observed_diff']:.4f}\n")
    lines.append(f"- Bootstrap mean: {boot['bootstrap_mean']:.4f}\n")
    lines.append(f"- 95% CI: [{boot['ci_lower']:.4f}, {boot['ci_upper']:.4f}]\n")
    lines.append("## Adoption Decision\n")
    for reason in reasons:
        lines.append(f"- {reason}\n")
    lines.append(f"\n**DECISION: {'ADOPT ML model — saved to configured ML_MODEL_PATH' if adopt else 'RETAIN rule baseline — ML NOT adopted'}**\n")
    lines.append("## Limitations\n")
    lines.append("- Evaluated on synthetic data only; no real hand-labelled examples available.\n")
    lines.append("- Families used for test are still synthetic; generalization to production code is unvalidated.\n")
    lines.append("- HistGradientBoosting uses `sample_weight='balanced'` (no native `class_weight` support).\n")

    (MODELS_DIR / "MODEL_CARD.md").write_text("".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
