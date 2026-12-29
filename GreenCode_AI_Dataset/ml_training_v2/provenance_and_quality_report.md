# Dataset Provenance & Quality Report (ml_training_v2)

- **Reliable training rows:** 220 across **72** independent function families
- **Provenance:** {'full_run_001': 50, 'phase4_new': 101, 'phase4_remeasure': 69}
- **Reliable label distribution:** {'IMPROVED': 185, 'INCONCLUSIVE': 22, 'REGRESSED': 13} (confirmed regressions across **8** independent families)
- **Excluded observations:** 177
- **Exclusion breakdown:** {'benchmark_execution_failed': 1, 'min_batch_below_5ms': 17, 'noisy_rel_iqr_above_0.30': 50, 'non_passed_correctness:CORRECTNESS_FAILED': 32, 'non_passed_correctness:EXECUTION_FAILED': 33, 'non_passed_correctness:GENERATION_FAILED': 14, 'non_passed_correctness:NEEDS_REVIEW': 1, 'non_passed_correctness:NO_CANDIDATE': 29}
