"""Phase 5 Steps 4-6: Grouped splitting, classifier & regressor training, evaluation, and artifact export.

Saves all artifacts separately to D:\GreenCode-AI\ml_models\phase5_v2\
Does NOT overwrite services/ai-ml/ml_models/ or integrate into the live extension.
"""
import collections
import datetime
import json
import pathlib
import platform
import sys

import joblib
import numpy as np
import pandas as pd
import sklearn
from scipy.stats import spearmanr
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

DATASET_CSV = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\consolidated_training_v2.csv")
SCHEMA_JSON = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\ml_training_v2\feature_schema_v2.json")
ARTIFACTS_DIR = pathlib.Path(r"D:\GreenCode-AI\ml_models\phase5_v2")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

SEED = 42


def rule_baseline_predict(df: pd.DataFrame) -> np.ndarray:
    return (
        (df["orig_has_membership_test"] == 1)
        & (df["orig_loop_depth"] >= 1)
        & (df["orig_has_unsafe_eval"] == 0)
        & (df["orig_has_side_effects"] == 0)
    ).to_numpy(dtype=int)


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y_true[mask])) - float(np.mean(y_prob[mask])))
    return round(float(ece), 4)


def eval_classifier(y_true: np.ndarray, y_pred: np.ndarray, y_prob: np.ndarray | None = None) -> dict:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fsr = float(fn / max(1, fn + tp))
    res = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "false_safe_rate": round(fsr, 4),
        "confusion_matrix": {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp)},
    }
    if y_prob is not None:
        res["brier_score"] = round(float(brier_score_loss(y_true, y_prob)), 4)
        res["ece_5bin"] = expected_calibration_error(y_true, y_prob, n_bins=5)
    return res


def eval_regressor(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    err = np.abs(y_true - y_pred)
    sp_corr, sp_p = spearmanr(y_true, y_pred)
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "spearman_r": round(float(0.0 if np.isnan(sp_corr) else sp_corr), 4),
        "spearman_p": round(float(1.0 if np.isnan(sp_p) else sp_p), 6),
        "error_p10": round(float(np.percentile(err, 10)), 4),
        "error_p50": round(float(np.percentile(err, 50)), 4),
        "error_p90": round(float(np.percentile(err, 90)), 4),
        "error_max": round(float(np.max(err)), 4),
    }


def main():
    df = pd.read_csv(DATASET_CSV)
    schema = json.loads(SCHEMA_JSON.read_text(encoding="utf-8"))
    features = schema["features"]

    # Verify zero NaN/nulls in features
    assert not df[features].isna().any().any(), "Missing feature values detected!"

    # Step 4: StratifiedGroupKFold (5 folds by function_id -> 3 train, 1 val, 1 test = 60/20/20%)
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

    train_fams = set(df.iloc[train_idx]["function_id"])
    val_fams = set(df.iloc[val_idx]["function_id"])
    test_fams = set(df.iloc[test_idx]["function_id"])
    assert not (train_fams & val_fams), "Leakage train/val!"
    assert not (train_fams & test_fams), "Leakage train/test!"
    assert not (val_fams & test_fams), "Leakage val/test!"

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

    df[["experiment_id", "function_id", "category", "candidate_source", "benchmark_status", "split"]].to_csv(
        ARTIFACTS_DIR / "split_assignments.csv", index=False
    )

    X_train, y_cls_train, y_reg_train = df.iloc[train_idx][features], df.iloc[train_idx]["is_reliable_improvement"].to_numpy(), df.iloc[train_idx]["log2_speedup"].to_numpy()
    X_val, y_cls_val, y_reg_val = df.iloc[val_idx][features], df.iloc[val_idx]["is_reliable_improvement"].to_numpy(), df.iloc[val_idx]["log2_speedup"].to_numpy()
    X_test, y_cls_test, y_reg_test = df.iloc[test_idx][features], df.iloc[test_idx]["is_reliable_improvement"].to_numpy(), df.iloc[test_idx]["log2_speedup"].to_numpy()

    # Step 5A: Classification Models
    cls_results = {"val": {}, "test": {}}
    cls_results["val"]["rule_baseline"] = eval_classifier(y_cls_val, rule_baseline_predict(df.iloc[val_idx]))
    cls_results["test"]["rule_baseline"] = eval_classifier(y_cls_test, rule_baseline_predict(df.iloc[test_idx]))

    # Tune/select simple regularization/depth on val only, never touching test
    classifiers = {
        "logistic_regression": Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=0.5, class_weight="balanced", max_iter=1000, random_state=SEED)),
        ]),
        "random_forest": RandomForestClassifier(
            n_estimators=200, max_depth=6, min_samples_leaf=3, class_weight="balanced", random_state=SEED
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=100, max_depth=4, min_samples_leaf=10, learning_rate=0.05, class_weight="balanced", random_state=SEED
        ),
    }

    for name, model in classifiers.items():
        model.fit(X_train, y_cls_train)
        for sp_name, X_sp, y_sp in [("val", X_val, y_cls_val), ("test", X_test, y_cls_test)]:
            pred = model.predict(X_sp)
            prob = model.predict_proba(X_sp)[:, 1]
            cls_results[sp_name][name] = eval_classifier(y_sp, pred, prob)
        joblib.dump(model, ARTIFACTS_DIR / f"classifier_{name}.joblib")

    # Step 5B: Regression Models (target: log2_speedup)
    reg_results = {"val": {}, "test": {}}
    dummy = DummyRegressor(strategy="median").fit(X_train, y_reg_train)
    reg_results["val"]["median_baseline"] = eval_regressor(y_reg_val, dummy.predict(X_val))
    reg_results["test"]["median_baseline"] = eval_regressor(y_reg_test, dummy.predict(X_test))

    regressors = {
        "ridge": Pipeline([
            ("scaler", StandardScaler()),
            ("reg", Ridge(alpha=10.0, random_state=SEED)),
        ]),
        "random_forest": RandomForestRegressor(
            n_estimators=200, max_depth=6, min_samples_leaf=3, random_state=SEED
        ),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            max_iter=100, max_depth=4, min_samples_leaf=10, learning_rate=0.05, random_state=SEED
        ),
    }

    for name, model in regressors.items():
        model.fit(X_train, y_reg_train)
        for sp_name, X_sp, y_sp in [("val", X_val, y_reg_val), ("test", X_test, y_reg_test)]:
            pred = model.predict(X_sp)
            reg_results[sp_name][name] = eval_regressor(y_sp, pred)
        joblib.dump(model, ARTIFACTS_DIR / f"regressor_{name}.joblib")

    # Step 6: Save metadata, schema, config, metrics, reproducibility
    (ARTIFACTS_DIR / "feature_schema.json").write_text(json.dumps(schema, indent=2), encoding="utf-8")
    (ARTIFACTS_DIR / "training_config.json").write_text(json.dumps({
        "seed": SEED,
        "split_method": "StratifiedGroupKFold(n_splits=5, groups=function_id)",
        "train_folds": [2, 3, 4],
        "val_fold": 1,
        "test_fold": 0,
        "split_summary": split_summary,
    }, indent=2), encoding="utf-8")

    metrics_payload = {
        "split_summary": split_summary,
        "classification": cls_results,
        "regression": reg_results,
    }
    (ARTIFACTS_DIR / "evaluation_metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    (ARTIFACTS_DIR / "model_metadata.json").write_text(json.dumps({
        "phase": "phase5_v2",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dataset": str(DATASET_CSV),
        "dataset_rows": int(len(df)),
        "independent_families": int(df["function_id"].nunique()),
        "feature_schema_version": schema["schema_version"],
        "feature_count": len(features),
        "integrated_into_extension": False,
    }, indent=2), encoding="utf-8")

    (ARTIFACTS_DIR / "reproducibility.json").write_text(json.dumps({
        "python_version": platform.python_version(),
        "sklearn_version": sklearn.__version__,
        "pandas_version": pd.__version__,
        "numpy_version": np.__version__,
        "random_seed": SEED,
        "os": platform.platform(),
    }, indent=2), encoding="utf-8")

    print("=== SPLIT SUMMARY ===")
    print(json.dumps(split_summary, indent=2))
    print("\n=== CLASSIFICATION (TEST) ===")
    print(json.dumps(cls_results["test"], indent=2))
    print("\n=== REGRESSION (TEST) ===")
    print(json.dumps(reg_results["test"], indent=2))
    print("\n=== CLASSIFICATION (VAL) ===")
    print(json.dumps(cls_results["val"], indent=2))
    print("\n=== REGRESSION (VAL) ===")
    print(json.dumps(reg_results["val"], indent=2))


if __name__ == "__main__":
    main()
