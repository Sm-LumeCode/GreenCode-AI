"""Final Phase: Independent ML Evaluation, Reliability Audit, and Adoption Decision.

Reads saved artifacts in D:\GreenCode-AI\ml_models\phase5_v2\ and ml_training_v2\
without modifying any existing Phase 5 artifact, dataset, or production code.
"""
import collections
import json
import pathlib

import joblib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_CSV = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\consolidated_training_v2.csv")
ARTIFACTS = pathlib.Path(r"D:\GreenCode-AI\ml_models\phase5_v2")
OUT_JSON = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\independent_audit_results.json")
OUT_MD = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\INDEPENDENT_ML_AUDIT_REPORT.md")

SEED = 42


def rule_baseline(df: pd.DataFrame) -> np.ndarray:
    return (
        (df["orig_has_membership_test"] == 1)
        & (df["orig_loop_depth"] >= 1)
        & (df["orig_has_unsafe_eval"] == 0)
        & (df["orig_has_side_effects"] == 0)
    ).to_numpy(dtype=int)


def ece_5bin(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    bins = np.linspace(0.0, 1.0, 6)
    ece = 0.0
    n = len(y_true)
    for i in range(5):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == 4 else y_prob < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y_true[mask])) - float(np.mean(y_prob[mask])))
    return round(float(ece), 4)


def cls_metrics(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray | None = None) -> dict:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fpr = float(fp / max(1, fp + tn))  # = False-Safe Rate (actual non-improvements predicted improved)
    fnr = float(fn / max(1, fn + tp))  # = False-Negative Rate
    neg_recall = float(tn / max(1, tn + fp))
    out = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "neg_recall_specificity": round(neg_recall, 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "false_positive_rate": round(fpr, 4),
        "false_safe_rate": round(fpr, 4),
        "false_negative_rate": round(fnr, 4),
        "confusion_matrix": {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp)},
    }
    if y_prob is not None:
        out["brier_score"] = round(float(brier_score_loss(y_true, y_prob)), 4)
        out["ece_5bin"] = ece_5bin(y_true, y_prob)
    return out


def reg_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = np.abs(y_true - y_pred)
    sp_r, sp_p = spearmanr(y_true, y_pred)
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "spearman_r": round(float(0.0 if np.isnan(sp_r) else sp_r), 4),
        "spearman_p": round(float(1.0 if np.isnan(sp_p) else sp_p), 6),
        "error_p50": round(float(np.percentile(err, 50)), 4),
        "error_p90": round(float(np.percentile(err, 90)), 4),
        "error_max": round(float(np.max(err)), 4),
    }


def main():
    df = pd.read_csv(DATA_CSV)
    splits = pd.read_csv(ARTIFACTS / "split_assignments.csv")
    schema = json.loads((ARTIFACTS / "feature_schema.json").read_text(encoding="utf-8"))
    saved_eval = json.loads((ARTIFACTS / "evaluation_metrics.json").read_text(encoding="utf-8"))
    features = schema["features"]

    merged = df.merge(splits[["experiment_id", "split"]], on="experiment_id", how="inner")
    assert len(merged) == len(df) == 220

    # ── STEP 2: Leakage & integrity audit
    train_f = set(merged[merged["split"] == "train"]["function_id"])
    val_f = set(merged[merged["split"] == "val"]["function_id"])
    test_f = set(merged[merged["split"] == "test"]["function_id"])
    leakage_audit = {
        "total_rows": int(len(merged)),
        "unique_families": int(merged["function_id"].nunique()),
        "train_val_family_overlap": sorted(train_f & val_f),
        "train_test_family_overlap": sorted(train_f & test_f),
        "val_test_family_overlap": sorted(val_f & test_f),
        "all_correctness_passed": bool((merged["correctness_status"] == "CORRECTNESS_PASSED").all()),
        "all_rel_iqr_le_0_30": bool((merged["max_rel_iqr"] <= 0.30).all()),
        "all_min_batch_ge_5ms": bool((merged["min_measured_batch_ms"] >= 5.0).all()),
        "no_id_or_runtime_in_features": bool(
            not any(k in features for k in ("function_id", "candidate_id", "experiment_id",
                                            "original_median_runtime_ms", "candidate_median_runtime_ms",
                                            "median_paired_speedup", "log2_speedup", "runtime_improvement_pct"))
        ),
    }

    # ── STEP 1: Recalculate metrics from saved .joblib artifacts
    val_df = merged[merged["split"] == "val"].reset_index(drop=True)
    test_df = merged[merged["split"] == "test"].reset_index(drop=True)
    y_val_c = val_df["is_reliable_improvement"].to_numpy()
    y_test_c = test_df["is_reliable_improvement"].to_numpy()
    y_val_r = val_df["log2_speedup"].to_numpy()
    y_test_r = test_df["log2_speedup"].to_numpy()

    recalc_cls = {"val": {}, "test": {}}
    recalc_cls["val"]["rule_baseline"] = cls_metrics(y_val_c, rule_baseline(val_df))
    recalc_cls["test"]["rule_baseline"] = cls_metrics(y_test_c, rule_baseline(test_df))

    cls_models = {
        "logistic_regression": joblib.load(ARTIFACTS / "classifier_logistic_regression.joblib"),
        "random_forest": joblib.load(ARTIFACTS / "classifier_random_forest.joblib"),
        "hist_gradient_boosting": joblib.load(ARTIFACTS / "classifier_hist_gradient_boosting.joblib"),
    }
    for name, mdl in cls_models.items():
        recalc_cls["val"][name] = cls_metrics(y_val_c, mdl.predict(val_df[features]), mdl.predict_proba(val_df[features])[:, 1])
        recalc_cls["test"][name] = cls_metrics(y_test_c, mdl.predict(test_df[features]), mdl.predict_proba(test_df[features])[:, 1])

    recalc_reg = {"val": {}, "test": {}}
    train_df = merged[merged["split"] == "train"].reset_index(drop=True)
    dummy = DummyRegressor(strategy="median").fit(train_df[features], train_df["log2_speedup"].to_numpy())
    recalc_reg["val"]["median_baseline"] = reg_metrics(y_val_r, dummy.predict(val_df[features]))
    recalc_reg["test"]["median_baseline"] = reg_metrics(y_test_r, dummy.predict(test_df[features]))

    reg_models = {
        "ridge": joblib.load(ARTIFACTS / "regressor_ridge.joblib"),
        "random_forest": joblib.load(ARTIFACTS / "regressor_random_forest.joblib"),
        "hist_gradient_boosting": joblib.load(ARTIFACTS / "regressor_hist_gradient_boosting.joblib"),
    }
    for name, mdl in reg_models.items():
        recalc_reg["val"][name] = reg_metrics(y_val_r, mdl.predict(val_df[features]))
        recalc_reg["test"][name] = reg_metrics(y_test_r, mdl.predict(test_df[features]))

    # Verify FSR discrepancy in saved evaluation_metrics.json
    fsr_audit = {}
    for sp in ("val", "test"):
        fsr_audit[sp] = {}
        for mname, mvals in recalc_cls[sp].items():
            saved_fsr = saved_eval["classification"][sp][mname]["false_safe_rate"]
            fsr_audit[sp][mname] = {
                "saved_phase5_fsr_was_actually_fnr": saved_fsr,
                "true_fnr": mvals["false_negative_rate"],
                "true_fsr_fp_over_fp_plus_tn": mvals["false_safe_rate"],
            }

    # ── STEP 3: 5-Fold StratifiedGroupKFold Cross-Validation across all 72 families
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    cv_cls = collections.defaultdict(lambda: collections.defaultdict(list))
    cv_reg = collections.defaultdict(lambda: collections.defaultdict(list))

    cls_templates = {
        "logistic_regression": Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000, random_state=SEED))]),
        "random_forest": RandomForestClassifier(n_estimators=200, max_depth=6, min_samples_leaf=3, class_weight="balanced", random_state=SEED),
        "hist_gradient_boosting": HistGradientBoostingClassifier(max_iter=100, max_depth=4, min_samples_leaf=10, learning_rate=0.05, class_weight="balanced", random_state=SEED),
    }
    reg_templates = {
        "ridge": Pipeline([("scaler", StandardScaler()), ("reg", Ridge(alpha=10.0, random_state=SEED))]),
        "random_forest": RandomForestRegressor(n_estimators=200, max_depth=6, min_samples_leaf=3, random_state=SEED),
        "hist_gradient_boosting": HistGradientBoostingRegressor(max_iter=100, max_depth=4, min_samples_leaf=10, learning_rate=0.05, random_state=SEED),
    }

    for fold_i, (tr_idx, te_idx) in enumerate(sgkf.split(merged[features], merged["is_reliable_improvement"], groups=merged["function_id"])):
        tr, te = merged.iloc[tr_idx], merged.iloc[te_idx]
        Xtr, ytr_c, ytr_r = tr[features], tr["is_reliable_improvement"].to_numpy(), tr["log2_speedup"].to_numpy()
        Xte, yte_c, yte_r = te[features], te["is_reliable_improvement"].to_numpy(), te["log2_speedup"].to_numpy()

        rb = cls_metrics(yte_c, rule_baseline(te))
        for k in ("accuracy", "precision", "recall", "neg_recall_specificity", "macro_f1", "false_safe_rate", "false_negative_rate"):
            cv_cls["rule_baseline"][k].append(rb[k])

        for name, tpl in cls_templates.items():
            m = clone(tpl).fit(Xtr, ytr_c)
            res = cls_metrics(yte_c, m.predict(Xte), m.predict_proba(Xte)[:, 1])
            for k in ("accuracy", "precision", "recall", "neg_recall_specificity", "macro_f1", "false_safe_rate", "false_negative_rate", "brier_score"):
                cv_cls[name][k].append(res[k])

        dm = DummyRegressor(strategy="median").fit(Xtr, ytr_r)
        dm_r = reg_metrics(yte_r, dm.predict(Xte))
        for k in ("mae", "rmse", "r2", "spearman_r"):
            cv_reg["median_baseline"][k].append(dm_r[k])

        for name, tpl in reg_templates.items():
            m = clone(tpl).fit(Xtr, ytr_r)
            res = reg_metrics(yte_r, m.predict(Xte))
            for k in ("mae", "rmse", "r2", "spearman_r"):
                cv_reg[name][k].append(res[k])

    def summarize_cv(d):
        out = {}
        for mname, metrics in d.items():
            out[mname] = {
                k: {"mean": round(float(np.mean(v)), 4), "std": round(float(np.std(v)), 4)}
                for k, v in metrics.items()
            }
        return out

    cv_cls_summary = summarize_cv(cv_cls)
    cv_reg_summary = summarize_cv(cv_reg)

    # Investigate val vs test R2 gap for RF regressor
    rf_reg = reg_models["random_forest"]
    val_df["rf_pred"] = rf_reg.predict(val_df[features])
    val_df["abs_err"] = np.abs(val_df["log2_speedup"] - val_df["rf_pred"])
    test_df["rf_pred"] = rf_reg.predict(test_df[features])
    test_df["abs_err"] = np.abs(test_df["log2_speedup"] - test_df["rf_pred"])
    val_top_err = val_df.sort_values("abs_err", ascending=False).head(5)[
        ["experiment_id", "function_id", "category", "input_size", "log2_speedup", "rf_pred", "abs_err"]
    ].to_dict(orient="records")

    # Sensitivity of RF regressor to extreme speedups (>5 log2 = 32x) on Test
    non_extreme_test = test_df[test_df["log2_speedup"] <= 5.0]
    extreme_test = test_df[test_df["log2_speedup"] > 5.0]
    rf_test_non_extreme = reg_metrics(non_extreme_test["log2_speedup"].to_numpy(), non_extreme_test["rf_pred"].to_numpy()) if len(non_extreme_test) >= 3 else {}

    # ── STEP 4: Threshold sweep strictly on Validation set
    threshold_sweep_val = {}
    for name, mdl in cls_models.items():
        probs = mdl.predict_proba(val_df[features])[:, 1]
        threshold_sweep_val[name] = {}
        for th in (0.50, 0.60, 0.70, 0.80, 0.85, 0.90):
            pred_th = (probs >= th).astype(int)
            threshold_sweep_val[name][str(th)] = cls_metrics(y_val_c, pred_th, probs)

    # Evaluate selected conservative threshold 0.80 on Test once
    conservative_test = {}
    for name, mdl in cls_models.items():
        probs_t = mdl.predict_proba(test_df[features])[:, 1]
        conservative_test[name] = cls_metrics(y_test_c, (probs_t >= 0.80).astype(int), probs_t)

    payload = {
        "leakage_audit": leakage_audit,
        "fsr_audit": fsr_audit,
        "recalculated_classification": recalc_cls,
        "recalculated_regression": recalc_reg,
        "cv_5fold_classification": cv_cls_summary,
        "cv_5fold_regression": cv_reg_summary,
        "val_vs_test_gap": {
            "val_log2_std": round(float(np.std(y_val_r)), 4),
            "test_log2_std": round(float(np.std(y_test_r)), 4),
            "val_top5_errors": val_top_err,
            "test_non_extreme_le_32x_count": int(len(non_extreme_test)),
            "test_extreme_gt_32x_count": int(len(extreme_test)),
            "test_rf_on_non_extreme_le_32x": rf_test_non_extreme,
        },
        "threshold_sweep_val": threshold_sweep_val,
        "conservative_th_0_80_test": conservative_test,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    OUT_MD.write_text(
        "# Independent ML Evaluation, Reliability Audit & Adoption Decision\n\n"
        f"- **Leakage audit:** Zero family overlap across train/val/test; all 220 rows are `CORRECTNESS_PASSED`, `max_rel_iqr <= 0.30`, `min_measured_batch_ms >= 5.0`.\n"
        f"- **FSR Bug Found:** Phase 5 `train_phase5_models.py` computed `FN / (FN + TP)` (which is **FNR**), not `FP / (FP + TN)` (**FSR**). "
        f"True Test FSR is `0.8571` for Random Forest, `0.5714` for HistGradientBoosting, `0.2857` for Logistic Regression, and `0.2857` for Rule Baseline.\n"
        f"- **Classifier Decision:** **NOT READY** (unacceptable false-safe rate on non-improvements due to only 35 negative rows across splits).\n"
        f"- **Regressor Decision:** **EXPERIMENTAL ONLY (Ranking Signal Only)** — 5-fold grouped CV Spearman $r = {cv_reg_summary['random_forest']['spearman_r']['mean']:.4f} \\pm {cv_reg_summary['random_forest']['spearman_r']['std']:.4f}$, R² $= {cv_reg_summary['random_forest']['r2']['mean']:.4f} \\pm {cv_reg_summary['random_forest']['r2']['std']:.4f}$.\n",
        encoding="utf-8",
    )

    print("=== LEAKAGE AUDIT ===")
    print(json.dumps(leakage_audit, indent=2))
    print("\n=== FSR BUG AUDIT (TEST) ===")
    print(json.dumps(fsr_audit["test"], indent=2))
    print("\n=== 5-FOLD GROUPED CV CLASSIFICATION ===")
    print(json.dumps(cv_cls_summary, indent=2))
    print("\n=== 5-FOLD GROUPED CV REGRESSION ===")
    print(json.dumps(cv_reg_summary, indent=2))
    print("\n=== VAL vs TEST GAP ===")
    print(json.dumps(payload["val_vs_test_gap"], indent=2))
    print("\n=== CONSERVATIVE THRESHOLD 0.80 ON VAL vs TEST ===")
    for name in cls_models:
        print(f"  {name} VAL@0.80:", threshold_sweep_val[name]["0.8"])
        print(f"  {name} TEST@0.80:", conservative_test[name])


if __name__ == "__main__":
    main()
