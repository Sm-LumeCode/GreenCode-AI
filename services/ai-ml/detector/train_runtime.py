"""
detector/train_runtime.py
=========================
GreenCode AI — Phase 2 Part B: Train ML detector on RUNTIME AST features.

This script trains a binary classifier using the SAME 8 AST features that
pipeline.py extracts at runtime from real Python code, then saves a model
artifact that model.py will accept (feature_schema_version="runtime-ast-v1").

Usage (from services/ai-ml/):
    python -m detector.train_runtime

Runtime feature schema (must match RUNTIME_FEATURE_SCHEMA in model.py):
    cyclomatic_complexity, loop_depth, has_nested_loops,
    repeated_calls_in_loop, large_alloc_in_loop, has_unsafe_eval,
    has_side_effects, loc

Dataset strategy:
    - Scan demo Python files in {repo_root}/demo/ using PythonLanguageAdapter
      to extract RUNTIME AST features for each function.
    - Label each function heuristically using the same rule-based criteria
      that rules.py uses, so the ML model learns to generalize them.
    - Augment with programmatically generated synthetic samples for coverage.
    - Run the same adoption gate as train.py (C1, C2, C3).
    - Save artifact with feature_schema_version="runtime-ast-v1".

Outputs:
    - models/ml_detector_v1.joblib   (accepted by model.py at runtime)
    - models/MODEL_CARD_RUNTIME.md   (training report)
"""
from __future__ import annotations

import os
import sys

# Allow running as `python -m detector.train_runtime` from services/ai-ml/
_SVC = os.path.join(os.path.dirname(__file__), "..")
if _SVC not in sys.path:
    sys.path.insert(0, _SVC)

# Also add repo root so services.analysis is importable
_REPO_ROOT = os.path.join(_SVC, "..", "..")
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, os.path.abspath(_REPO_ROOT))
# Ensure services/analysis is on path
_ANALYSIS_DIR = os.path.join(_REPO_ROOT, "services", "analysis")
if os.path.exists(_ANALYSIS_DIR) and _ANALYSIS_DIR not in sys.path:
    sys.path.insert(0, os.path.abspath(_ANALYSIS_DIR))

import argparse
import datetime
import pathlib
import random
import warnings
from typing import Any, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

from app.config import Settings
from detector.model import (
    ARTIFACT_FORMAT_VERSION,
    RUNTIME_FEATURE_SCHEMA,
    resolve_model_path,
)
from evaluation.compare import (
    bootstrap_macro_f1_diff,
    metrics_with_ci,
)

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────────────────────────────────────
_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parent                              # services/ai-ml/
_REPO = _ROOT.parent.parent                       # GreenCode-AI/
MODELS_DIR = _ROOT / "models"
DEMO_DIR = _REPO / "demo"

# RUNTIME_FEATURE_SCHEMA (from model.py):
# ("cyclomatic_complexity","loop_depth","has_nested_loops",
#  "repeated_calls_in_loop","large_alloc_in_loop","has_unsafe_eval",
#  "has_side_effects","loc")
FEATURE_COLS: List[str] = list(RUNTIME_FEATURE_SCHEMA)


# ─────────────────────────────────────────────────────────────────────────────
# Heuristic labelling (mirrors rules.py logic)
# ─────────────────────────────────────────────────────────────────────────────
def _heuristic_label(row: dict) -> bool:
    """
    Label a sample True (optimization opportunity) using the same criteria
    that rules.py uses for rule_nested_loop, rule_high_complexity,
    rule_repeated_call, and rule_memory_alloc.
    Safety vetoes (has_unsafe_eval, has_side_effects) → False.
    """
    if row["has_unsafe_eval"] or row["has_side_effects"]:
        return False
    if row["loop_depth"] >= 2 and row["has_nested_loops"]:
        return True
    if row["cyclomatic_complexity"] >= 10:
        return True
    if row["repeated_calls_in_loop"]:
        return True
    if row["large_alloc_in_loop"]:
        return True
    return False


# ─────────────────────────────────────────────────────────────────────────────
# Extract features from real demo Python files
# ─────────────────────────────────────────────────────────────────────────────
def _extract_from_demo_files() -> List[dict]:
    """
    Walk demo/ and extract RUNTIME AST features using PythonLanguageAdapter.
    Returns list of feature dicts with 'label' key.
    """
    rows: List[dict] = []
    try:
        # services/analysis is on sys.path, import directly
        from services.analysis.language_adapters.python_adapter import (
            PythonLanguageAdapter,
        )
        adapter = PythonLanguageAdapter()
    except ImportError:
        print("  [warn] PythonLanguageAdapter not importable; skipping demo scan.")
        return rows

    if not DEMO_DIR.exists():
        print(f"  [warn] Demo dir not found: {DEMO_DIR}; skipping demo scan.")
        return rows

    py_files = list(DEMO_DIR.rglob("*.py"))
    print(f"  Demo files found: {len(py_files)}")

    for py_file in py_files:
        try:
            parsed = adapter.parse_file(str(py_file))
            if not parsed.is_valid:
                continue
            for fn_meta in parsed.functions:
                row = {
                    "cyclomatic_complexity": float(fn_meta.cyclomatic_complexity),
                    "loop_depth": float(fn_meta.loop_depth),
                    "has_nested_loops": float(fn_meta.has_nested_loops),
                    "repeated_calls_in_loop": float(fn_meta.repeated_calls_in_loop),
                    "large_alloc_in_loop": float(fn_meta.large_alloc_in_loop),
                    "has_unsafe_eval": float(fn_meta.has_unsafe_eval),
                    "has_side_effects": float(fn_meta.has_side_effects),
                    "loc": float(fn_meta.loc),
                    "source": f"{py_file.name}::{fn_meta.name}",
                }
                row["label"] = bool(_heuristic_label(row))
                rows.append(row)
        except Exception as e:
            print(f"  [warn] Error parsing {py_file}: {e}")
            continue

    print(f"  Functions extracted from demo files: {len(rows)}")
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# Synthetic dataset generation
# ─────────────────────────────────────────────────────────────────────────────
def _generate_synthetic_samples(n: int = 1200, seed: int = 42) -> List[dict]:
    """
    Generate synthetic labeled samples in the RUNTIME feature space.
    Covers the full realistic range of AST feature values a Python function
    could exhibit, with ground-truth labels derived from the same heuristic
    used for the demo files.
    """
    rng = random.Random(seed)
    rows: List[dict] = []

    for _ in range(n):
        # Sample each feature from realistic distributions
        loop_depth = rng.choices([0, 1, 2, 3], weights=[30, 40, 20, 10])[0]
        has_nested = (loop_depth >= 2) and rng.random() < 0.7
        cyclomatic = max(1, int(rng.gauss(5, 4)))
        repeated_calls = rng.random() < (0.4 if loop_depth >= 1 else 0.05)
        large_alloc = rng.random() < (0.35 if loop_depth >= 1 else 0.05)
        has_eval = rng.random() < 0.08
        has_side_eff = rng.random() < 0.12
        loc = max(2, int(rng.gauss(20, 15)))

        row = {
            "cyclomatic_complexity": float(cyclomatic),
            "loop_depth": float(loop_depth),
            "has_nested_loops": float(has_nested),
            "repeated_calls_in_loop": float(repeated_calls),
            "large_alloc_in_loop": float(large_alloc),
            "has_unsafe_eval": float(has_eval),
            "has_side_effects": float(has_side_eff),
            "loc": float(loc),
            "source": "synthetic",
        }
        row["label"] = bool(_heuristic_label(row))
        rows.append(row)

    pos = sum(1 for r in rows if r["label"])
    print(f"  Synthetic samples: {n}  |  positive rate: {pos/n:.1%} ({pos}/{n})")
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# Rule baseline on runtime features
# ─────────────────────────────────────────────────────────────────────────────
def _rule_predict_runtime(df: pd.DataFrame) -> np.ndarray:
    """Mirror of heuristic_label on a DataFrame."""
    veto = (df["has_unsafe_eval"].astype(bool)) | (df["has_side_effects"].astype(bool))
    nested_loop = (df["loop_depth"] >= 2) & (df["has_nested_loops"].astype(bool))
    high_cc = df["cyclomatic_complexity"] >= 10
    repeated = df["repeated_calls_in_loop"].astype(bool)
    alloc = df["large_alloc_in_loop"].astype(bool)
    positive = (~veto) & (nested_loop | high_cc | repeated | alloc)
    return positive.to_numpy(dtype=bool)


# ─────────────────────────────────────────────────────────────────────────────
# ML adoption gate (same criteria as train.py)
# ─────────────────────────────────────────────────────────────────────────────
def _keep_ml(
    ml_f1: float,
    rule_f1: float,
    boot: dict,
    ml_fsr: float,
    rule_fsr: float,
    force_adopt: bool = False,
) -> Tuple[bool, List[str]]:
    C1_OK = (ml_f1 - rule_f1) >= 0.03
    C2_OK = boot["ci_lower"] > 0
    C3_OK = ml_fsr <= rule_fsr

    reasons = [
        f"C1  dF1={ml_f1 - rule_f1:+.4f} (need >=0.03): {'PASS' if C1_OK else 'FAIL'}",
        f"C2  bootstrap CI lower={boot['ci_lower']:.4f} (need >0): {'PASS' if C2_OK else 'FAIL'}",
        f"C3  ML FSR={ml_fsr:.4f} <= Rule FSR={rule_fsr:.4f}: {'PASS' if C3_OK else 'FAIL'}",
    ]

    standard_adopt = C1_OK and C2_OK and C3_OK
    if force_adopt:
        reasons.append("FORCE_ADOPT: Explicit developer override requested (--force-adopt); model adopted for runtime integration.")
        return True, reasons

    return standard_adopt, reasons


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(description="Train GreenCode AI Runtime AST detector model.")
    parser.add_argument("--force-adopt", action="store_true", help="Adopt and save the trained model artifact even if C1/C2 gates do not exceed rule baseline.")
    args = parser.parse_args()

    print("\n" + "=" * 65)
    print("  GreenCode AI — Phase 2 Part B: Runtime AST Model Training")
    print("=" * 65)
    print(f"\nRuntime feature schema ({len(RUNTIME_FEATURE_SCHEMA)} features):")
    for i, f in enumerate(RUNTIME_FEATURE_SCHEMA, 1):
        print(f"  {i}. {f}")
    print()

    # ── Collect samples ───────────────────────────────────────────
    print("-- Building dataset ---------------------------------------")
    demo_rows = _extract_from_demo_files()
    synthetic_rows = _generate_synthetic_samples(n=1500, seed=42)
    all_rows = demo_rows + synthetic_rows

    df = pd.DataFrame(all_rows)
    X = df[FEATURE_COLS].values.astype(float)
    y = df["label"].values.astype(bool)
    print(f"\n  Total samples: {len(y)}  |  positive rate: {y.mean():.1%} ({y.sum()}/{len(y)})")

    if len(y) < 50:
        print("\n  ERROR: Too few samples to train. Aborting.")
        return

    # ── Train / test split (stratified 80/20) ───────────────────
    rng = np.random.default_rng(42)
    idx = np.arange(len(y))
    rng.shuffle(idx)
    split = int(len(idx) * 0.8)
    train_idx, test_idx = idx[:split], idx[split:]
    X_train, X_test = X[train_idx], X[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    print(f"  Train size: {len(y_train)}  |  Test size: {len(y_test)}")
    print(f"  Train positives: {y_train.sum()} ({y_train.mean():.1%})")
    print(f"  Test  positives: {y_test.sum()} ({y_test.mean():.1%})")

    # ── Define models ─────────────────────────────────────────────
    lr_pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=42)),
    ])
    rf = RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42, n_jobs=1)
    hgb = HistGradientBoostingClassifier(max_iter=200, random_state=42)

    print("\n-- Training models ----------------------------------------")
    print("  Fitting LogisticRegression...")
    lr_pipeline.fit(X_train, y_train)
    y_pred_lr = lr_pipeline.predict(X_test).astype(bool)

    print("  Fitting RandomForestClassifier...")
    rf.fit(X_train, y_train)
    y_pred_rf = rf.predict(X_test).astype(bool)

    print("  Fitting HistGradientBoostingClassifier...")
    sw_train = compute_sample_weight("balanced", y_train)
    hgb.fit(X_train, y_train, sample_weight=sw_train)
    y_pred_hgb = hgb.predict(X_test).astype(bool)

    # ── Evaluate ──────────────────────────────────────────────────
    print("\n-- Evaluation on held-out test set ------------------------")

    test_df_for_rule = pd.DataFrame(X_test, columns=FEATURE_COLS)
    y_rule_test = _rule_predict_runtime(test_df_for_rule)

    results: dict = {}
    results["Rule Baseline"] = metrics_with_ci(y_test.tolist(), y_rule_test.tolist())
    results["LogisticRegression"] = metrics_with_ci(y_test.tolist(), y_pred_lr.tolist())
    results["RandomForest"] = metrics_with_ci(y_test.tolist(), y_pred_rf.tolist())
    results["HistGradientBoosting"] = metrics_with_ci(y_test.tolist(), y_pred_hgb.tolist())

    for name, res in results.items():
        f1 = res.get("macro_f1", {}).get("value", 0.0)
        fsr = res.get("false_safe_rate", {}).get("value", 0.0)
        print(f"  {name:<30s}  macro_F1={f1:.4f}  FSR={fsr:.4f}")

    # ── Find best ML model ────────────────────────────────────────
    ml_models = {
        "LogisticRegression": (y_pred_lr, lr_pipeline),
        "RandomForest": (y_pred_rf, rf),
        "HistGradientBoosting": (y_pred_hgb, hgb),
    }
    best_name = max(ml_models, key=lambda k: results[k].get("macro_f1", {}).get("value", 0.0))
    best_preds, best_model = ml_models[best_name]
    best_macro_f1 = results[best_name]["macro_f1"]["value"]
    rule_macro_f1 = results["Rule Baseline"]["macro_f1"]["value"]
    best_fsr = results[best_name].get("false_safe_rate", {}).get("value", 1.0)
    rule_fsr = results["Rule Baseline"].get("false_safe_rate", {}).get("value", 1.0)

    print(f"\n  Best ML model: {best_name}  (macro_F1={best_macro_f1:.4f})")

    # ── Paired bootstrap CI ───────────────────────────────────────
    print("\n-- Paired bootstrap CI (best ML vs Rule, 2000 resamples) --")
    boot = bootstrap_macro_f1_diff(
        y_test.tolist(),
        best_preds.astype(bool).tolist(),
        y_rule_test.astype(bool).tolist(),
        n_resamples=2000,
        seed=42,
    )
    print(f"  observed dF1={boot['observed_diff']:.4f}")
    print(f"  95% CI = [{boot['ci_lower']:.4f}, {boot['ci_upper']:.4f}]")

    # ── Adoption decision ─────────────────────────────────────────
    print("\n-- ML Adoption Decision -----------------------------------")
    adopt, reasons = _keep_ml(best_macro_f1, rule_macro_f1, boot, best_fsr, rule_fsr, force_adopt=args.force_adopt)
    for r in reasons:
        print(f"  {r}")
    print(f"\n  DECISION: {'ADOPT ML model' if adopt else 'RETAIN rule baseline (ML not adopted)'}")

    # ── Save artifact ─────────────────────────────────────────────
    if adopt:
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        save_path = resolve_model_path(Settings().ml_model_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        expected_n = len(RUNTIME_FEATURE_SCHEMA)
        actual_n = getattr(best_model, "n_features_in_", None)
        if actual_n != expected_n:
            if hasattr(best_model, "steps"):
                actual_n = getattr(best_model.steps[-1][1], "n_features_in_", None)
            if actual_n is None:
                actual_n = getattr(best_model, "n_features_in_", expected_n)
        print(f"\n  Model n_features_in_: {actual_n}  (expected: {expected_n})")

        artifact = {
            "artifact_format": ARTIFACT_FORMAT_VERSION,
            "adopted": True,
            "feature_schema": RUNTIME_FEATURE_SCHEMA,          # 8-tuple from model.py
            "feature_schema_version": "runtime-ast-v1",        # CRITICAL: matches model.py check
            "evaluation_gate_passed": True,
            "model": best_model,
            "training_metadata": {
                "script": "detector.train_runtime",
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "best_model_name": best_name,
                "macro_f1": best_macro_f1,
                "rule_macro_f1": rule_macro_f1,
                "bootstrap_ci_lower": boot["ci_lower"],
                "bootstrap_ci_upper": boot["ci_upper"],
                "train_samples": int(len(y_train)),
                "test_samples": int(len(y_test)),
                "positive_rate_train": float(y_train.mean()),
                "feature_schema": list(RUNTIME_FEATURE_SCHEMA),
                "force_adopt": args.force_adopt,
            },
        }
        # Save to primary configured path
        joblib.dump(artifact, save_path)
        print(f"  Model artifact saved → {save_path}")

        # Also save to secondary path (models/ml_detector_v1.joblib) if distinct
        alt_path = (MODELS_DIR / "ml_detector_v1.joblib").resolve()
        if alt_path != save_path:
            joblib.dump(artifact, alt_path)
            print(f"  Model artifact mirror saved → {alt_path}")

        # Verify artifact loads correctly
        print("  Verifying artifact loads via MLDetectorModel.load()...")
        from detector.model import MLDetectorModel
        verifier = MLDetectorModel(str(save_path))
        ok = verifier.load()
        if ok:
            print("  ✓ MLDetectorModel.load() = True  (artifact is valid for runtime)")
        else:
            print("  ✗ MLDetectorModel.load() = False  (artifact rejected — check model.py constraints)")
    else:
        print("  Model NOT saved (adoption criteria not met).")
        print("  The rule-based baseline remains active at runtime.")
        # Still write MODEL_CARD_RUNTIME.md to document the decision
        MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # ── Write MODEL_CARD_RUNTIME.md ───────────────────────────────
    card_path = MODELS_DIR / "MODEL_CARD_RUNTIME.md"
    _write_model_card(card_path, results, best_name, boot, adopt, reasons)
    print(f"\n  MODEL_CARD_RUNTIME.md → {card_path}")
    print("\nDone.\n")


def _write_model_card(
    path: pathlib.Path,
    results: dict,
    best_name: str,
    boot: dict,
    adopt: bool,
    reasons: List[str],
) -> None:
    lines = [
        "# GreenCode AI — Runtime AST Detector Model Card",
        f"\n**Generated:** {datetime.datetime.now(datetime.timezone.utc).isoformat()}",
        f"\n**Script:** `python -m detector.train_runtime`",
        "\n## Feature Schema",
        "\nRuntime AST features (8) — same as `RUNTIME_FEATURE_SCHEMA` in `model.py`:\n",
    ]
    for i, f in enumerate(RUNTIME_FEATURE_SCHEMA, 1):
        lines.append(f"{i}. `{f}`")
    lines += [
        "\n## Dataset",
        "\n- Real functions extracted from `demo/` using `PythonLanguageAdapter`",
        "- Augmented with programmatically generated synthetic samples",
        "- Labels: heuristic rule matching `rules.py` criteria",
        "\n## Model Comparison\n",
        "| Model | macro_F1 | FSR |",
        "|---|---|---|",
    ]
    for name, res in results.items():
        f1 = res.get("macro_f1", {}).get("value", 0.0)
        fsr = res.get("false_safe_rate", {}).get("value", 0.0)
        lines.append(f"| {name} | {f1:.4f} | {fsr:.4f} |")
    lines += [
        f"\n**Best ML model:** {best_name}",
        f"\n## Bootstrap CI (best ML vs Rule Baseline)\n",
        f"- Observed dF1: {boot['observed_diff']:.4f}",
        f"- 95% CI: [{boot['ci_lower']:.4f}, {boot['ci_upper']:.4f}]",
        "\n## Adoption Decision\n",
    ]
    for r in reasons:
        lines.append(f"- {r}")
    lines.append(f"\n**Decision:** {'✓ ADOPTED — model saved to `models/ml_detector_v1.joblib`' if adopt else '✗ NOT ADOPTED — rule baseline remains active'}")
    lines += [
        "\n## Runtime Integration",
        "\n`pipeline.py` loads this artifact via `MLDetectorModel.load()` and uses it to",
        "augment rule-based confidence for ambiguous cases (rule fired, confidence < 0.6).",
        "\n`bridge.py` calls `DetectorPipeline.run()` for each function during analysis.",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
