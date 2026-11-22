# GreenCode AI — Runtime AST Detector Model Card

**Generated:** 2026-11-22T14:28:42.506654+00:00

**Script:** `python -m detector.train_runtime`

## Feature Schema

Runtime AST features (8) — same as `RUNTIME_FEATURE_SCHEMA` in `model.py`:

1. `cyclomatic_complexity`
2. `loop_depth`
3. `has_nested_loops`
4. `repeated_calls_in_loop`
5. `large_alloc_in_loop`
6. `has_unsafe_eval`
7. `has_side_effects`
8. `loc`

## Dataset

- Real functions extracted from `demo/` using `PythonLanguageAdapter`
- Augmented with programmatically generated synthetic samples
- Labels: heuristic rule matching `rules.py` criteria

## Model Comparison

| Model | macro_F1 | FSR |
|---|---|---|
| Rule Baseline | 1.0000 | 0.0000 |
| LogisticRegression | 0.9868 | 0.0070 |
| RandomForest | 1.0000 | 0.0000 |
| HistGradientBoosting | 1.0000 | 0.0000 |

**Best ML model:** RandomForest

## Bootstrap CI (best ML vs Rule Baseline)

- Observed dF1: 0.0000
- 95% CI: [0.0000, 0.0000]

## Adoption Decision

- C1  dF1=+0.0000 (need >=0.03): FAIL
- C2  bootstrap CI lower=0.0000 (need >0): FAIL
- C3  ML FSR=0.0000 <= Rule FSR=0.0000: PASS
- FORCE_ADOPT: Explicit developer override requested (--force-adopt); model adopted for runtime integration.

**Decision:** ✓ ADOPTED — model saved to `models/ml_detector_v1.joblib`

## Runtime Integration

`pipeline.py` loads this artifact via `MLDetectorModel.load()` and uses it to
augment rule-based confidence for ambiguous cases (rule fired, confidence < 0.6).

`bridge.py` calls `DetectorPipeline.run()` for each function during analysis.