"""Phase 7 Tasks 4, 5 & 6: Final ML training, grouped CV, independent evaluation, and Phase 5 comparison.

Saves all new artifacts strictly under D:\GreenCode-AI\ml_models\phase7_v3\
Does NOT overwrite D:\GreenCode-AI\ml_models\phase5_v2\ or modify production code.
"""
import collections
import datetime
import json
import pathlib
import platform

import joblib
import numpy as np
import pandas as pd
import sklearn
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

DATA_CSV = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v3\consolidated_training_v3.csv")
SCHEMA_JSON = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v3\feature_schema_v3.json")
P5_AUDIT_JSON = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\independent_audit_results.json")
OUT_DIR = pathlib.Path(r"D:\GreenCode-AI\ml_models\phase7_v3")
OUT_DIR.mkdir(parents=True, exist_ok=True)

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
    fsr = float(fp / max(1, fp + tn))  # False-Safe Rate = FP / (FP + TN)
    fnr = float(fn / max(1, fn + tp))  # False-Negative Rate = FN / (FN + TP)
    neg_recall = float(tn / max(1, tn + fp))
    out = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "neg_recall_specificity": round(neg_recall, 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "false_safe_rate": round(fsr, 4),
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
    schema = json.loads(SCHEMA_JSON.read_text(encoding="utf-8"))
    features = schema["features"]
    assert not df[features].isna().any().any(), "Missing feature values!"

    # Leakage verification
    assert not any(k in features for k in (
        "function_id", "candidate_id", "experiment_id",
        "original_median_runtime_ms", "candidate_median_runtime_ms",
        "median_paired_speedup", "log2_speedup", "runtime_improvement_pct",
    ))
    assert (df["correctness_status"] == "CORRECTNESS_PASSED").all()
    assert (df["max_rel_iqr"] <= 0.30).all()
    assert (df["min_measured_batch_ms"] >= 5.0).all()

    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    folds = list(sgkf.split(df[features], df["is_reliable_improvement"], groups=df["function_id"]))

    test_idx = folds[0][1]
    val_idx = folds[1][1]
    train_idx = np.concatenate([folds[2][1], folds[3][1], folds[4][1]])

    split_col = np.empty(len(df), dtype=object)
    split_col[train_idx] = "train"
    split_col[val_idx] = "val"
    split_col[test_idx] = "test"
    df["split"] = split_col

    tf = set(df.iloc[train_idx]["function_id"])
    vf = set(df.iloc[val_idx]["function_id"])
    tef = set(df.iloc[test_idx]["function_id"])
    assert not (tf & vf) and not (tf & tef) and not (vf & tef)

    split_summary = {}
    for name, idx in [("train", train_idx), ("val", val_idx), ("test", test_idx)]:
        sub = df.iloc[idx]
        split_summary[name] = {
            "rows": int(len(sub)),
            "families": int(sub["function_id"].nunique()),
            "pos_improved": int((sub["is_reliable_improvement"] == 1).sum()),
            "neg_not_improved": int((sub["is_reliable_improvement"] == 0).sum()),
            "regressed_rows": int((sub["benchmark_status"] == "REGRESSED").sum()),
        }

    df[["experiment_id", "function_id", "dataset_cohort", "category", "candidate_source", "benchmark_status", "split"]].to_csv(
        OUT_DIR / "split_assignments.csv", index=False
    )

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

    # ── 5-fold StratifiedGroupKFold CV across all 87 families
    cv_cls = collections.defaultdict(lambda: collections.defaultdict(list))
    cv_reg = collections.defaultdict(lambda: collections.defaultdict(list))
    for tr_i, te_i in folds:
        tr, te = df.iloc[tr_i], df.iloc[te_i]
        Xtr, ytr_c, ytr_r = tr[features], tr["is_reliable_improvement"].to_numpy(), tr["log2_speedup"].to_numpy()
        Xte, yte_c, yte_r = te[features], te["is_reliable_improvement"].to_numpy(), te["log2_speedup"].to_numpy()

        rb = cls_metrics(yte_c, rule_baseline(te))
        for k in ("accuracy", "precision", "recall", "neg_recall_specificity", "f1", "macro_f1", "false_safe_rate", "false_negative_rate"):
            cv_cls["rule_baseline"][k].append(rb[k])
        for name, tpl in cls_templates.items():
            m = clone(tpl).fit(Xtr, ytr_c)
            res = cls_metrics(yte_c, m.predict(Xte), m.predict_proba(Xte)[:, 1])
            for k in ("accuracy", "precision", "recall", "neg_recall_specificity", "f1", "macro_f1", "false_safe_rate", "false_negative_rate", "brier_score", "ece_5bin"):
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
        return {
            m: {k: {"mean": round(float(np.mean(v)), 4), "std": round(float(np.std(v)), 4)} for k, v in metrics.items()}
            for m, metrics in d.items()
        }

    cv_cls_summary = summarize_cv(cv_cls)
    cv_reg_summary = summarize_cv(cv_reg)

    # ── Held-out split training & artifact export
    X_tr, y_tr_c, y_tr_r = df.iloc[train_idx][features], df.iloc[train_idx]["is_reliable_improvement"].to_numpy(), df.iloc[train_idx]["log2_speedup"].to_numpy()
    X_va, y_va_c, y_va_r = df.iloc[val_idx][features], df.iloc[val_idx]["is_reliable_improvement"].to_numpy(), df.iloc[val_idx]["log2_speedup"].to_numpy()
    X_te, y_te_c, y_te_r = df.iloc[test_idx][features], df.iloc[test_idx]["is_reliable_improvement"].to_numpy(), df.iloc[test_idx]["log2_speedup"].to_numpy()

    heldout_cls = {"val": {}, "test": {}}
    heldout_cls["val"]["rule_baseline"] = cls_metrics(y_va_c, rule_baseline(df.iloc[val_idx]))
    heldout_cls["test"]["rule_baseline"] = cls_metrics(y_te_c, rule_baseline(df.iloc[test_idx]))
    for name, tpl in cls_templates.items():
        m = clone(tpl).fit(X_tr, y_tr_c)
        heldout_cls["val"][name] = cls_metrics(y_va_c, m.predict(X_va), m.predict_proba(X_va)[:, 1])
        heldout_cls["test"][name] = cls_metrics(y_te_c, m.predict(X_te), m.predict_proba(X_te)[:, 1])
        joblib.dump(m, OUT_DIR / f"classifier_{name}.joblib")

    heldout_reg = {"val": {}, "test": {}}
    dm = DummyRegressor(strategy="median").fit(X_tr, y_tr_r)
    heldout_reg["val"]["median_baseline"] = reg_metrics(y_va_r, dm.predict(X_va))
    heldout_reg["test"]["median_baseline"] = reg_metrics(y_te_r, dm.predict(X_te))
    for name, tpl in reg_templates.items():
        m = clone(tpl).fit(X_tr, y_tr_r)
        heldout_reg["val"][name] = reg_metrics(y_va_r, m.predict(X_va))
        heldout_reg["test"][name] = reg_metrics(y_te_r, m.predict(X_te))
        joblib.dump(m, OUT_DIR / f"regressor_{name}.joblib")

    # Save Phase 5 vs Phase 7 comparison
    p5 = json.loads(P5_AUDIT_JSON.read_text(encoding="utf-8"))
    comparison = {
        "phase5_5fold_cv_classification": p5["cv_5fold_classification"],
        "phase7_5fold_cv_classification": cv_cls_summary,
        "phase5_5fold_cv_regression": p5["cv_5fold_regression"],
        "phase7_5fold_cv_regression": cv_reg_summary,
    }

    (OUT_DIR / "feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    (OUT_DIR / "evaluation_metrics.json").write_text(json.dumps({
        "split_summary": split_summary,
        "heldout_classification": heldout_cls,
        "heldout_regression": heldout_reg,
        "cv_5fold_classification": cv_cls_summary,
        "cv_5fold_regression": cv_reg_summary,
        "phase5_vs_phase7": comparison,
    }, indent=2), encoding="utf-8")
    (OUT_DIR / "model_metadata.json").write_text(json.dumps({
        "phase": "phase7_v3",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dataset": str(DATA_CSV),
        "dataset_rows": int(len(df)),
        "independent_families": int(df["function_id"].nunique()),
        "feature_count": len(features),
        "integrated_into_extension": False,
        "python_version": platform.python_version(),
        "sklearn_version": sklearn.__version__,
        "random_seed": SEED,
    }, indent=2), encoding="utf-8")

    print("=== SPLIT SUMMARY (87 families, 258 rows) ===")
    print(json.dumps(split_summary, indent=2))
    print("\n=== PHASE 7 5-FOLD GROUPED CV CLASSIFICATION ===")
    print(json.dumps(cv_cls_summary, indent=2))
    print("\n=== PHASE 7 5-FOLD GROUPED CV REGRESSION ===")
    print(json.dumps(cv_reg_summary, indent=2))
    print("\n=== PHASE 7 HELD-OUT TEST CLASSIFICATION ===")
    print(json.dumps(heldout_cls["test"], indent=2))
    print("\n=== PHASE 7 HELD-OUT TEST REGRESSION ===")
    print(json.dumps(heldout_reg["test"], indent=2))


if __name__ == "__main__":
    main()
