# Independent ML Evaluation, Reliability Audit & Adoption Decision

- **Leakage audit:** Zero family overlap across train/val/test; all 220 rows are `CORRECTNESS_PASSED`, `max_rel_iqr <= 0.30`, `min_measured_batch_ms >= 5.0`.
- **FSR Bug Found:** Phase 5 `train_phase5_models.py` computed `FN / (FN + TP)` (which is **FNR**), not `FP / (FP + TN)` (**FSR**). True Test FSR is `0.8571` for Random Forest, `0.5714` for HistGradientBoosting, `0.2857` for Logistic Regression, and `0.2857` for Rule Baseline.
- **Classifier Decision:** **NOT READY** (unacceptable false-safe rate on non-improvements due to only 35 negative rows across splits).
- **Regressor Decision:** **EXPERIMENTAL ONLY (Ranking Signal Only)** — 5-fold grouped CV Spearman $r = 0.6646 \pm 0.0610$, R² $= 0.4490 \pm 0.1976$.
