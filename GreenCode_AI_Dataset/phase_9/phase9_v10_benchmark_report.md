# Phase 9 v10 benchmark pilot report

**Scope:** Exactly two correctness-passed candidates from two independent families were measured. `P9_LI_001` was excluded from the pre-benchmark allowlist and does not occur in any v10 benchmark raw, result, or validation record. No v9/earlier results were combined. No candidate was regenerated or edited, no model was trained, and no result was promoted into a training dataset.

## Candidate identity and pre-benchmark gates

| Family / candidate | Pattern and contract | Candidate ID | Source SHA-256 | Contract section SHA-256 | Candidate raw file SHA-256 | Verification |
|---|---|---|---|---|---|---|
| P9_NL_001 | `PY-ORDERED-MULTI-MATCH-001` v1.0.0 / v10.0 | `503a4eeb-707a-4b4e-8a0b-afdf610cfcdb` | `02b8700e714f8b0342818283cf189f7a970d44e8537f41fd1253d2a4be2c4eff` | `380b09dacf86b024969fb191f01d5eb7e35cceb259c4db07c78e6ac39d1b0e0b` | `d8875eae0107426151733dd08e01537bc0ad3bc5a643f1371fb5ce9e9c5f9644` | `CORRECTNESS_PASSED` |
| P9_RL_001 | `PY-REPEATED-DICT-LOOKUP-001` v1.0.0 / v10.0 | `45c4b71e-3e9b-4277-8730-a9fe54d44878` | `cbeb99ed1afcdc4fbab96ca72ca088f233ff479990d118906c5f0d5566f4bccc` | `b4f1b48a0493909e9f3a9097aca7bcb428edb0f4a54e84358cf007ba8e248808` | `2fb6cb45ea1a07fcfae4730368c988e97ddbb478344f0da93d752d9f50fda7dc` | `CORRECTNESS_PASSED` |

Pre-benchmark validation passed for both candidates: family, pattern, candidate ID, source, contract, family-spec file, candidate file, normalized collector-declared candidate hash, and saved correctness result all match the v10 generation ledger. The normalized candidate text SHA-256 values were `b301a12ad0e23a6ff84469c617ced0c5e587adcfd1843f4dc77b22cf5b677f5d` (NL) and `e497042db2a4fc53aa1104168ea012593441b9430515fe588895bee050bb3dc9` (RL). Raw Windows candidate file hashes are shown in the table and match the exact candidate hashes from canonical verification. The existing canonical benchmark and common helper hashes also matched `results/benchmark_context_v9.json`.

`prebenchmark_validation_v10.json` stores the gate-by-gate evidence. The fresh output directory was created only after all gates passed. P9_LI_001 was explicitly recorded as excluded because canonical verification failed.

## Method

- Used the unchanged `GreenCode_AI_Dataset/scripts/run_benchmarks.py` worker and `analyse()` implementation. The v10 adapter only supplies the family-specific v10 workload builder and approved candidate paths.
- Speedup convention is the existing paired ratio: **original elapsed time / candidate elapsed time**. Values above 1 favor the candidate.
- Each workload used 3 warmup pairs followed by 20 measured pairs, with 10 original-first and 10 candidate-first measured pairs. The canonical worker selects a batch size targeting at least 5 ms, then records each timing. All 46 records per experiment (6 warmup timing rows and 40 measured timing rows) were saved.
- Confidence intervals use the existing 10,000-resample paired bootstrap with a 95% interval and the predeclared per-workload bootstrap seed.
- Reliability requires minimum measured batch duration at least 5 ms and maximum relative IQR no greater than 0.30. Reliability failures are `UNCERTAIN` regardless of CI. Reliable labels require the full CI above 1.05 for `IMPROVED`, below 0.95 for `REGRESSED`, otherwise `UNCERTAIN`.
- One measured run was made per workload. No selective remeasurements were performed. All timing records, including workloads that missed the minimum duration, were retained.
- Workloads came from v10 family specs: NL sizes 8, 80, 400; RL sizes 8, 200, 2,000. These have different builders and are not pooled.
- Environment: Python 3.14.0, Windows 11, Intel64 Family 6 Model 170 Stepping 4. Energy was not measured or used.

## Workload results

Times and IQRs are milliseconds per function call, as computed by the unchanged canonical analyzer. The CI is over paired speedup ratios.

| Family | Workload size | Original median (IQR) ms | Candidate median (IQR) ms | Median paired speedup | 95% paired bootstrap CI | Min measured batch ms | Max relative IQR | Reliability | Label |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| P9_NL_001 | 8 | 0.005522 (0.001247) | 0.006288 (0.001640) | 0.8787 | [0.8063, 0.9997] | 3.9268 | 0.2608 | Fail: below 5 ms | **UNCERTAIN** |
| P9_NL_001 | 80 | 0.306391 (0.049005) | 0.050575 (0.014964) | 6.1197 | [5.6105, 6.6849] | 5.0911 | 0.2959 | Pass | **IMPROVED** |
| P9_NL_001 | 400 | 8.609120 (0.668540) | 0.289198 (0.020588) | 29.5511 | [28.4178, 31.7641] | 8.5848 | 0.0777 | Pass | **IMPROVED** |
| P9_RL_001 | 8 | 0.000619 (0.000056) | 0.001113 (0.000151) | 0.5448 | [0.5092, 0.5974] | 4.2916 | 0.1356 | Fail: below 5 ms | **UNCERTAIN** |
| P9_RL_001 | 200 | 0.016556 (0.002952) | 0.028137 (0.001186) | 0.5837 | [0.5554, 0.6250] | 7.4930 | 0.1783 | Pass | **REGRESSED** |
| P9_RL_001 | 2,000 | 0.163720 (0.020434) | 0.274141 (0.020671) | 0.6002 | [0.5707, 0.6543] | 4.8884 | 0.1248 | Fail: below 5 ms | **UNCERTAIN** |

The two RL intervals below 0.95 correspond to slower candidate medians, but only the intermediate workload passed reliability and is labeled `REGRESSED`. The small and large RL observations remain `UNCERTAIN` because their minimum measured batches were under 5 ms. The small NL candidate was also slower by median, but its interval and reliability gate do not support a directional label. No noise-based remeasurement was attempted.

## Raw evidence and independent validation

- `raw_timing_observations_v10.jsonl`: **276 records**, 6 workloads × 46 records. Every workload has 3 warmup pairs and 20 measured pairs. Measured order is balanced 10/10.
- `benchmark_results_v10.jsonl`: 6 workload-level summaries, each linked to the exact family, collector attempt, candidate ID/hash, source hash, pattern, contract version, and input size.
- Independent recomputation from saved raw observations passed **382 checks, 0 failed**. It verified row counts, no duplicate `(experiment, phase, pair, implementation)` keys, complete pair membership, balanced order, matched batch calls, median paired speedups, 95% bootstrap bounds, runtime medians/IQRs, minimum duration, relative-IQR reliability, final labels, and source/candidate/contract/pattern/workload identity.
- Execution failures: **0**. Reliability failures: **3** (NL n=8; RL n=8 and n=2,000). All records from these workloads remain in the raw file and their labels are `UNCERTAIN`.

There are six workload observations from **two independent families**. The two improved observations belong to P9_NL_001; the reliable regression belongs to P9_RL_001. Workloads are not counted as independent families, and no family-level aggregate or general performance claim is made. This pilot does not establish broad performance behavior or production readiness.

## Deviations and limitations

- The first benchmark-wrapper invocation stopped before starting a workload because its parent process lacked the Phase 9 directory on `sys.path`. It produced no timing rows. The path was corrected; the six planned runs then completed. No measurement was discarded or repeated.
- Three observations failed the minimum duration gate. They remain `UNCERTAIN`; no thresholds were changed and no selective rerun was made.
- These conclusions apply only to the two named candidates and their predeclared synthetic workload builders. They do not support promotion to training data or extrapolation to other functions/workloads.

## Outputs

Created only under `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/`:

- `prebenchmark_validation_v10.json`
- `benchmark_worker_adapter_v10.py`
- `raw_timing_observations_v10.jsonl`
- `benchmark_results_v10.jsonl`
- `benchmark_context_v10.json`
- `validate_v10_benchmark.py`
- `benchmark_validation_v10.json`
- `phase9_v10_benchmark_report.md`

No Phase 9 v9 evidence, Phase 8 data, v3/v4 training data, models, benchmark implementation, verifier, production code, UI, or energy estimator was changed. P9_LI_001 was not benchmarked. Stop here pending separate approval for any dataset promotion or model-training work.
