# Phase 8 collection report - batch 1

**Scope:** 20 new independent family definitions, candidate generation, correctness adjudication, and paired benchmark collection.  
**Method approval:** user approved the 95% paired bootstrap and 1.05/0.95 decision band for this batch.  
**No model training was performed.**

## Collection outcome

- Created **20 new function families**, five in each of the four categories. IDs are `LTS_031 to LTS_035`, `NL_031 to NL_035`, `LI_031 to LI_035`, and `RL_031 to RL_035`.
- Parsed and inventoried **120 existing family definitions** across the earlier three 40-family cohorts. The new IDs are unique and disjoint from all 120 prior IDs.
- Reviewed the prior task titles/contracts and function implementations for semantic overlap. Revised the first draft where it duplicated prior work (rectangle overlap, point-neighbor pair checks, affine calibration, monthly compounding, regex line filtering, vector projection, catalog joins, and ordered de-duplication). The final task inventory is in `family_metadata_v8.csv`; prior definitions and source hashes are in `prior_family_source_inventory_v8.csv`.

## Candidate and correctness outcomes

There were **40 provider attempts**, one demo and one LLM attempt per family. Generation states: **17 generated**, **15 no change**, **3 refused**, **3 provider errors**, and **2 explicitly not regenerated after contract revision**. No candidate was hand-authored.
Correctness outcomes across the 40 attempts: **9 passed**, **6 failed**, **2 execution/syntax failures**. The remaining attempts did not produce a runnable candidate: 15 no change, 3 refused, 3 generation errors, and 2 invalidated by a contract revision.
Nine passing variants belong to **6 independent families**. Each candidate was compared with its original on deterministic edge cases, 500 seeded small generated instances, and each planned benchmark input. Return values, raised exception type/message, and argument state were compared. Failed candidates were never benchmarked.

All rejected and non-adjudicated attempts, including failure details, are recorded in `rejected_candidates_v8.jsonl`. Candidate generation details are in `candidates_manifest_v8.csv`; correctness rows are in `correctness_results_v8.csv`. Superseded provider outputs from revised contracts are retained and explicitly excluded in `invalidated_candidate_artifacts_v8.csv`.

## Paired benchmark results

The established collector worker and analysis function were used without changing the benchmark code. Six correctness-passing families produced **27 workload observations** across three workload sizes per candidate variant. These are repeated workload/candidate observations, not independent families. The raw file contains **1242 timing records**: 27 experiments times (3 warm-up pairs + 20 measured pairs) times 2 implementations.
With the approved two-sided 95% paired percentile bootstrap over 20 paired speedup ratios (10,000 resamples), the 1.05/0.95 decision band, maximum relative-IQR limit 0.30, and minimum observed batch duration 5 ms, outcomes are:
- **16 reliable IMPROVED workload observations**.
- **11 UNCERTAIN workload observations**, including those that failed benchmark reliability checks.
- **0 reliable REGRESSED observations**.
- Three of the 11 uncertain observations were reliable measurements whose confidence intervals did not clear either decision boundary. Eight were unreliable (three exceeded the relative-IQR threshold, seven had a measured batch shorter than 5 ms, with overlap).

All 27 summary rows were recomputed from their exact raw pair records and matched the saved paired median, speedup, interval, medians, and IQR values. Raw and summary rows retain candidate/original paths, candidate hashes, workload and seed, timestamp, Python/OS/CPU, collector and worker hashes, and approved protocol settings. There were no benchmark execution failures. The independent Phase 8 unit suite passed all 6 tests. Energy was unavailable and was not used as a label. Details are in `results/benchmark_validation_v8.json`.

## Family coverage and target status

The batch contributes 20 new family definitions, but only six families yielded a correctness-passing candidate and benchmark observations. Only two of the four categories (`list_to_set` and `nested_loops`) have benchmark evidence. There are no benchmarked `loop_invariant` or `repeated_lookup` candidates in this batch. The demo and LLM providers were both attempted; no Phase 8 handwritten reference source existed, and no handwritten candidates were created.

The negative-family programme target is **not met**. This batch produced **0 confirmed regression families** and only two families with at least one reliable uncertain observation. It does not establish the requested additional 14 regression families or 27 negative-class families. Do not count multiple candidates or workload sizes as independent families.

## Limitations

- LLM output availability and semantic correctness were uneven. Multiple generated candidates failed correctness or did not parse. These failures are preserved rather than repaired into candidates.
- Most eligible candidates used list-to-set membership rewrites, so the measured effects primarily characterize that transformation and these workload builders. The observations do not establish category-wide or source-wide behavior.
- The current batch is not balanced for adverse performance outcomes. No regression was observed; this is not evidence that the transformations are universally safe.
- Workload builders are controlled synthetic input construction for these newly specified tasks, not evidence of field prevalence. They were not used to fabricate performance labels; all labels came from actual paired timing.
- No energy measurements were available.

## Outputs

- `original_functions/`: 20 original implementations by category.
- `family_metadata_v8.csv`, `design_manifest_v8.json`, and `behavioral_specifications_v8.md`: family metadata and frozen contracts.
- `prior_family_source_inventory_v8.csv`: source path, signature, hash, and documented contract for all 120 prior families.
- `specs_phase8.py` and `tests/test_phase8_collection.py`: seeded workload builders and independent checks.
- `candidates_manifest_v8.csv`, `generation_checkpoint_v8.json`, and `invalidated_candidate_artifacts_v8.csv`: provider attempts, checkpoint, and superseded output inventory.
- `correctness_results_v8.csv` and `rejected_candidates_v8.jsonl`: all candidate dispositions.
- `results/raw_timing_observations_v8.jsonl`, `results/benchmark_results_v8.csv`, `results/benchmark_execution_failures_v8.csv`, and `results/benchmark_validation_v8.json`: raw paired timings, summaries, execution failures, and reproducibility checks.
- `run_correctness_v8.py`, `run_benchmarks_v8.py`, and `benchmark_worker_v8.py`: reproducible Phase 8 collection runners.

The only intended repository additions are under `GreenCode_AI_Dataset/phase_8/`. Existing phase datasets, v3/v4 files, models, and production code were left unchanged.
