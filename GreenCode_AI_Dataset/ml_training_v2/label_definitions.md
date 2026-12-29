# Label Definitions (ml_training_v2)

- `is_reliable_improvement`: `1` iff `correctness_status == 'CORRECTNESS_PASSED'`, `max_rel_iqr <= 0.30`, `min_measured_batch_ms >= 5.0`, and `benchmark_status == 'IMPROVED'`; `0` for reliable `REGRESSED` or reliable `INCONCLUSIVE`.
- `log2_speedup`: `log2(median_paired_speedup)` computed strictly from paired reliable measurements.
- `energy_status`: `unavailable` across all rows (never treated as 0 or used as ML target).
