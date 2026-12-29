# Phase 9 v10 dataset-promotion readiness audit

**Disposition:** retain the v10 pilot as separately versioned evidence. Do not append it to the frozen v4 dataset or use it for a new training experiment. The pilot has useful outcome evidence from two independent correctness-passed families, including one reliable regression family, but it is too small and not split-compatible with v4's freeze-before-outcomes policy.

## Scope and method

This was a read-only audit of the saved records. No candidate was regenerated, no benchmark was run, no dataset was promoted, and no model was trained or evaluated. Labels below apply the requested v4 method: 95% paired bootstrap confidence intervals, `IMPROVED` only when the full interval is above 1.05, `REGRESSED` only when the full interval is below 0.95, and `UNCERTAIN` otherwise. Reliability failures remain `UNCERTAIN`. Correctness failures are not performance labels.

The benchmark's paired ratio convention is original elapsed time divided by candidate elapsed time. The stored intervals use 10,000 paired bootstrap resamples. The audit does not combine workloads into family-level performance labels.

## Hash and lineage validation

The following identities were cross-checked across the generation report, pre-generation and pre-benchmark gates, attempt ledger, family specs, verification results, candidate files, benchmark context, result rows, and raw timing rows:

| Family | Attempt ID | Candidate ID | Source raw SHA-256 | Contract section SHA-256 | Candidate raw SHA-256 | Canonical verification |
|---|---|---|---|---|---|---|
| P9_NL_001 | `780d5524-e77f-4851-97a1-7e2fc278fb1e` | `503a4eeb-707a-4b4e-8a0b-afdf610cfcdb` | `02b8700e714f8b0342818283cf189f7a970d44e8537f41fd1253d2a4be2c4eff` | `380b09dacf86b024969fb191f01d5eb7e35cceb259c4db07c78e6ac39d1b0e0b` | `d8875eae0107426151733dd08e01537bc0ad3bc5a643f1371fb5ce9e9c5f9644` | Passed |
| P9_RL_001 | `04d31125-456f-4cb2-b188-b8a1c62238c1` | `45c4b71e-3e9b-4277-8730-a9fe54d44878` | `cbeb99ed1afcdc4fbab96ca72ca088f233ff479990d118906c5f0d5566f4bccc` | `b4f1b48a0493909e9f3a9097aca7bcb428edb0f4a54e84358cf007ba8e248808` | `2fb6cb45ea1a07fcfae4730368c988e97ddbb478344f0da93d752d9f50fda7dc` | Passed |
| P9_LI_001 | `972ece2c-edbc-44d9-a5ba-c04921185f3f` | `3fcd0826-29f4-4eff-8838-7da366935064` | Present in generation lineage; not benchmarked | Present in generation lineage; not benchmarked | `049668c40fba1a5dbb0fdfb9ba7eb3e0f45b34f2d075aeede3a1d79603d7a478` | Failed |

The family-spec file SHA-256 is `4827272573ccab430724b5c0f1d3cf922dd77290405f6124b0f0fd31c3d3d2c1`; the contract-addenda file SHA-256 is `c764569e0cc5b5ad7672c09c6296337678fd799f342fcc5887ddba46f54907eb`. The normalized candidate text hashes are `b301a12ad0e23a6ff84469c617ced0c5e587adcfd1843f4dc77b22cf5b677f5d` (NL) and `e497042db2a4fc53aa1104168ea012593441b9430515fe588895bee050bb3dc9` (RL). Raw Windows candidate-file hashes match the identities in canonical verification and benchmark records; normalized text hashes are separately recorded because line-ending normalization changes the byte sequence.

For both measured candidates, the family ID, attempt, candidate ID, source, contract, pattern/version, candidate hash, correctness result, and each benchmark result row agree. Raw timing rows link to the corresponding benchmark experiment and implementation pair. The benchmark context records the canonical worker and helper identities consistent with the existing Phase 9 methodology. The saved independent validation reports 382 checks passed and zero failed.

**Lineage limitation:** the generation response was not durably captured directly by the wrapper. The attempt ledger contains an explicitly identified reconstructed response snapshot based on the canonical collector manifest and unchanged candidate file. Its normalized hash matches the recorded collector text hash, and the raw candidate file hash matches the verification and benchmark identity. This supports byte identity for the saved candidate but is weaker than a contemporaneously persisted full provider response. Keep this limitation with any promoted lineage record.

## Proposed workload labels

The table applies the v4 label rule to the six saved workload observations. Times are milliseconds per call. Reliability requires the existing duration and relative-IQR checks; a failed reliability gate overrides any apparent CI direction.

| Family | Workload size | Median paired speedup | 95% paired bootstrap CI | Reliability | Proposed label | Reason |
|---|---:|---:|---:|---|---|---|
| P9_NL_001 | 8 | 0.8787 | [0.8063, 0.9997] | Failed: minimum batch 3.9268 ms | UNCERTAIN | Reliability failure; no directional label |
| P9_NL_001 | 80 | 6.1197 | [5.6105, 6.6849] | Passed | IMPROVED | Entire CI is above 1.05 |
| P9_NL_001 | 400 | 29.5511 | [28.4178, 31.7641] | Passed | IMPROVED | Entire CI is above 1.05 |
| P9_RL_001 | 8 | 0.5448 | [0.5092, 0.5974] | Failed: minimum batch 4.2916 ms | UNCERTAIN | Reliability failure; no directional label |
| P9_RL_001 | 200 | 0.5837 | [0.5554, 0.6250] | Passed | REGRESSED | Entire CI is below 0.95 |
| P9_RL_001 | 2,000 | 0.6002 | [0.5707, 0.6543] | Failed: minimum batch 4.8884 ms | UNCERTAIN | Reliability failure; no directional label |

There were 20 measured pairs and 3 warmup pairs per workload, with 10 original-first and 10 candidate-first measured pairs. The raw file contains 276 timing rows: 6 workloads × 46 rows (6 warmup timing rows plus 40 measured timing rows). Three workload observations failed the minimum measured batch duration gate. Their raw observations remain preserved and their labels remain `UNCERTAIN`. No selective remeasurement or threshold change was made.

P9_LI_001 is excluded from performance labels, not marked `UNCERTAIN`. Canonical correctness failed on deterministic edge case `([], object())`: the verifier reported a mismatch in repr-based comparison of memory-address-bearing objects despite empty-list outputs. Regardless of the suspected comparison artifact, the recorded canonical result is failure, so it is ineligible for performance labeling and benchmarking under the required gate.

## Family-level evidence counts

| Independent family | Benchmark workload observations | Reliable improved | Reliable regressed | Uncertain | Correctness/performance eligibility status |
|---|---:|---:|---:|---:|---|
| P9_NL_001 | 3 | 2 | 0 | 1 | Correctness passed; two improved and one unreliable/uncertain workload |
| P9_RL_001 | 3 | 0 | 1 | 2 | Correctness passed; one reliable regression and two unreliable/uncertain workloads |
| P9_LI_001 | 0 | 0 | 0 | 0 | Correctness failed; excluded from performance labels |
| **Total** | **6** | **2** | **1** | **3** | **2 benchmarked independent families; one excluded family** |

The 6 rows are workload observations from 2 independent families, not 6 independent examples. P9_NL_001 contributes one family with improved workload evidence; P9_RL_001 contributes one family with a confirmed regression. The independent regression-family count added by this pilot is therefore one, not three. Do not assign a single aggregate label to either family from these workload rows.

## Compatibility with the v4 schema and frozen split

The v4 registry has 87 independent families and 258 reliable observations. Its Phase 7 assignments are frozen at 49 train, 21 validation, and 17 test families (153, 52, and 53 observations). None of the three P9 IDs appears in `family_registry_v4.csv`.

The v4 schema has family, category, candidate-source, cohort/provenance, split, and outcome concepts that can represent these records. A promotion would also need to preserve v10 raw pairs, paired interval method/confidence, reliability status/reason, correctness eligibility, hashes, and workload provenance rather than flattening them into a point label. The existing v3 training CSV does not itself carry all those interval and reliability fields, so promotion requires a versioned mapping or dataset schema that retains the richer evidence.

The v4 split policy requires new family IDs and split/cohort assignment to be frozen before candidate outcomes or benchmark labels are available. It reserves later external cohorts in advance; otherwise, its deterministic family-ID hash rule assigns development families before labels. No v10 pre-outcome split reservation is recorded, and its outcomes are now known. Retrospectively hashing or assigning these families would violate the freeze-before-label procedure. Therefore these records cannot be appended to v4 while preserving its stated protocol. Keep v4 unchanged and, if later approved, use a new dataset/registry version with a prospective split manifest. Do not use these already-observed outcomes to choose a favorable split.

## Negative-class and training-readiness assessment

The existing v4 summary reports 27 families with negative-class observations and 14 families with confirmed regressions. Its split evidence is limited for evaluating regression detection: the frozen test split has 7 negative-class families but only 1 family with a regressed row (1 regressed observation), while validation has 2 regression families and train has 11. Category/source coverage is also uneven: the historical registry has no confirmed loop-invariant regression family, one nested-loop regression family, and 11 of its 14 regression families in repeated lookup. Demo-source coverage is only one family in v4.

This pilot adds one reliable regression family, P9_RL_001, and no new reliable negative family from the NL workload because its short workload failed reliability. The regression is in repeated lookup, a category already accounting for most historical regression families. It does not resolve loop-invariant regression coverage, materially broaden candidate-source diversity, or create an independent held-out test cohort. P9_LI_001 adds no performance evidence.

**Training decision: not ready for another meaningful training experiment.** The new evidence is only two independent benchmarked families, has no pre-frozen v4 split, and provides just one additional regression family in an already represented category/source. The current evidence does not support a useful new estimate of false-safe behavior or generalization. This is a readiness judgment from the observed split and coverage limitations, not a newly invented sample-size cutoff.

The v4 negative-class collection specification set planning targets of at least 27 additional independent negative-class families and at least 14 families with confirmed regressions. These are collection targets, not guarantees or a statistical training threshold. If this pilot's new family is counted only for planning progress (without changing v4), it contributes one confirmed regression family toward those stated targets: 26 additional negative-class families and at least 13 additional regression families remain relative to the stated targets. Because the one reliable result is also a negative-class observation, it contributes to both target tallies. These residuals do not by themselves establish when training becomes meaningful; held-out family/category/source coverage must also be adequate under a prospective split.

## Evidence gaps and next collection phase

The next phase should continue collection rather than promote or train. Before outcomes are collected, publish a new versioned family registry, assign each genuinely independent family to a development split or a reserved later external cohort, and freeze the manifest. Prioritize independent loop-invariant and nested-loop families and source diversity, while retaining repeated-lookup cases for balance. Do not select families based on anticipated regression outcomes. For every family, preserve canonical correctness status separately from performance outcomes, exact source/contract/candidate hashes, complete generation lineage, raw paired timings, interval method and seed, reliability decisions, and workload definitions. Count one family once regardless of workload count.

Keep unreliable measurements in the ledger as `UNCERTAIN`; use only the prespecified reliability procedure for any remeasurement. Obtain additional independent families with reliable negative evidence and confirmed regressions as they naturally occur. Meet the v4 collection-plan targets as planning objectives, then reassess family-level split coverage, negative-class support, category/source balance, and external-test adequacy before proposing any model experiment. Do not treat reaching a target count as automatic training approval.

## Audited files

Read and cross-checked:

- `GreenCode_AI_Dataset/phase_9/phase9_v10_generation_verification_report.md`
- `GreenCode_AI_Dataset/phase_9/phase9_v10_benchmark_report.md`
- `GreenCode_AI_Dataset/phase_9/phase9_contract_addenda_v10.md`
- `GreenCode_AI_Dataset/phase_9/family_specs_v10.py`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/pre_generation_checks.json`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/attempt_ledger.jsonl`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/verification_results_v10.jsonl`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/` family manifests, candidate files, and attempt records for P9_NL_001, P9_LI_001, and P9_RL_001
- `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/prebenchmark_validation_v10.json`
- `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/benchmark_context_v10.json`
- `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/raw_timing_observations_v10.jsonl`
- `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/benchmark_results_v10.jsonl`
- `GreenCode_AI_Dataset/phase_9/v10_benchmark_001/benchmark_validation_v10.json`
- `GreenCode_AI_Dataset/ml_training_v4/label_contract_v4.md`
- `GreenCode_AI_Dataset/ml_training_v4/label_methodology_decision_report_v4.md`
- `GreenCode_AI_Dataset/ml_training_v4/family_registry_v4.csv`
- `GreenCode_AI_Dataset/ml_training_v4/family_registry_summary_v4.json`
- `GreenCode_AI_Dataset/ml_training_v4/negative_class_collection_spec_v4.md`
- `GreenCode_AI_Dataset/ml_training_v4/split_policy_v4.md`
- `GreenCode_AI_Dataset/ml_training_v3/consolidated_training_v3.csv` (schema header only)
- `GreenCode_AI_Dataset/scripts/run_benchmarks.py` and the benchmark helper identified by the saved Phase 9 benchmark context (read-only methodology identity check)

Only this audit report is created. No dataset, registry, label, candidate, benchmark evidence, model, or production file is changed.
